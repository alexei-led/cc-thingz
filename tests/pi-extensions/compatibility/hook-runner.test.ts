import { EventEmitter } from "node:events";
import { beforeEach, describe, expect, it, mock, spyOn } from "bun:test";

import { HOOK_RUNNER_INVOKE_CHANNEL } from "../../../src/plugins/pi/extensions/extensions/shared/hook-bridge.js";

// ---------------------------------------------------------------------------
// Module mocks — must be established before the first import of hook-runner
// ---------------------------------------------------------------------------

const execQueue: Array<{ exitCode: number; stdout: string; stderr: string; spawnError?: string }> = [];
const capturedCommands: string[] = [];
const capturedSpawnOptions: unknown[] = [];
const capturedExecutables: string[] = [];
const settingsFiles = new Map<string, string>();
const commands = new Map<string, { handler: (args: string, ctx: ReturnType<typeof makeCtx>) => Promise<void> }>();
const bundledHooksConfigPath = `${process.cwd()}/src/plugins/pi/extensions/extensions/hooks.json`;
// Synthetic user-hook fixture. Shipped defaults are empty; portable hooks
// run through agentbundler-hooks.ts and must not be duplicated there.
const runnerFixtureConfig = JSON.stringify({
	hooks: {
		SessionStart: [
			{
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/session-start.py",
						timeout: 5,
					},
				],
			},
		],
		PreToolUse: [
			{
				matcher: "Write|Edit|MultiEdit",
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/file-protector.py",
						timeout: 10,
					},
				],
			},
			{
				matcher: "Bash",
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/git-guardrails.sh",
						timeout: 10,
					},
				],
			},
			{
				matcher: "ExitPlanMode",
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/custom-plan-review.py",
						timeout: 1740,
					},
				],
			},
		],
		PostToolUse: [
			{
				matcher: "Write|Edit|MultiEdit",
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/smart-lint.sh",
						timeout: 120,
					},
				],
			},
		],
		Stop: [
			{
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/test-runner.sh",
						timeout: 120,
					},
				],
			},
		],
		Notification: [
			{
				hooks: [
					{
						type: "command",
						command: "${PI_HOOKS_DIR}/notify.sh",
						timeout: 10,
						async: true,
					},
				],
			},
		],
	},
});
const originalPiCodingAgentDir = process.env.PI_CODING_AGENT_DIR;
let capturedStdin = "";

mock.module("node:child_process", () => ({
	spawn: (_cmd: string, args: string[], options: unknown) => {
		capturedSpawnOptions.push(options);
		capturedExecutables.push(_cmd);
		capturedCommands.push(args.join(" "));
		const resp = execQueue.shift() ?? { exitCode: 0, stdout: "", stderr: "" };
		const child = Object.assign(new EventEmitter(), {
			stdin: Object.assign(new EventEmitter(), {
				end: (data: string) => {
					capturedStdin = data;
				},
				destroy: () => {},
			}),
			stdout: new EventEmitter(),
			stderr: new EventEmitter(),
			unref: () => {},
		});
		setTimeout(() => {
			if (resp.spawnError) {
				child.emit("error", new Error(resp.spawnError));
				return;
			}
			child.stdout.emit("data", Buffer.from(resp.stdout));
			child.stderr.emit("data", Buffer.from(resp.stderr));
			child.emit("close", resp.exitCode);
		}, 0);
		return child;
	},
}));

mock.module("node:fs", () => ({
	readFileSync: (path: string) => {
		const content = settingsFiles.get(path);
		if (typeof content === "string") return content;
		throw Object.assign(new Error("ENOENT"), { code: "ENOENT" });
	},
	writeFileSync: (path: string, data: string) => {
		settingsFiles.set(path, data);
	},
	mkdirSync: () => undefined,
	existsSync: () => false,
	readdirSync: () => [],
	statSync: () => ({ isDirectory: () => false, size: 0 }),
	renameSync: () => undefined,
	rmSync: () => undefined,
	mkdtempSync: (prefix: string) => `${prefix}mock`,
	appendFileSync: () => undefined,
}));

mock.module("node:os", () => ({ homedir: () => "/tmp/test-home" }));
mock.module("@earendil-works/pi-coding-agent", () => ({
	CONFIG_DIR_NAME: ".pi",
	getAgentDir: () => process.env.PI_CODING_AGENT_DIR || "/tmp/test-home/.pi/agent",
}));

// ---------------------------------------------------------------------------
// Dynamic import (after mocks are registered)
// ---------------------------------------------------------------------------

const {
	default: hookRunner,
	_resetForTesting,
	toCcToolName,
	matcherMatches,
	matchingGroups,
} = await import("../../../src/plugins/pi/extensions/extensions/hook-runner/index.ts");

type EventHandler = (...args: unknown[]) => unknown;
const handlers = new Map<string, EventHandler>();
const busHandlers = new Map<string, (payload: unknown) => void>();

const fakePi = {
	on: (event: string, h: EventHandler) => handlers.set(event, h),
	registerCommand: (
		name: string,
		command: {
			handler: (args: string, ctx: ReturnType<typeof makeCtx>) => Promise<void>;
		},
	) => commands.set(name, command),
	sendUserMessage: mock(() => {}),
	events: {
		on: (channel: string, handler: (payload: unknown) => void) => {
			busHandlers.set(channel, handler);
			return () => busHandlers.delete(channel);
		},
		emit: (channel: string, payload: unknown) => {
			const handler = busHandlers.get(channel);
			handler?.(payload);
		},
	},
};

hookRunner(fakePi as any);

function makeCtx(
	overrides: {
		cwd?: string;
		sessionId?: string;
		idle?: boolean;
		select?: string;
		editor?: string;
	} = {},
) {
	return {
		hasUI: true,
		cwd: overrides.cwd ?? "/workspace",
		sessionManager: { getSessionId: () => overrides.sessionId ?? "sess-test" },
		ui: {
			notify: mock(),
			select: mock(async () => overrides.select),
			editor: mock(async () => overrides.editor),
		},
		isIdle: () => overrides.idle ?? true,
	};
}

beforeEach(() => {
	_resetForTesting();
	execQueue.length = 0;
	capturedCommands.length = 0;
	capturedSpawnOptions.length = 0;
	capturedExecutables.length = 0;
	settingsFiles.clear();
	settingsFiles.set(bundledHooksConfigPath, runnerFixtureConfig);
	if (originalPiCodingAgentDir === undefined) {
		delete process.env.PI_CODING_AGENT_DIR;
	} else {
		process.env.PI_CODING_AGENT_DIR = originalPiCodingAgentDir;
	}
	capturedStdin = "";
	fakePi.sendUserMessage.mockClear();
});

// ---------------------------------------------------------------------------
// Pure utility functions
// ---------------------------------------------------------------------------

describe("toCcToolName", () => {
	it.each([
		["bash", "Bash"],
		["write", "Write"],
		["edit", "Edit"],
		["multiedit", "MultiEdit"],
		["read", "Read"],
		["grep", "Grep"],
		["find", "Glob"],
		["subagent", "Agent"],
		["ask_user_question", "AskUserQuestion"],
		["ls", "Ls"],
		["AlreadyCamel", "AlreadyCamel"],
	])("%s → %s", (input, expected) => {
		expect(toCcToolName(input)).toBe(expected);
	});
});

describe("matcherMatches", () => {
	it.each([
		[undefined, "Write", true],
		["", "Write", true],
		["*", "Write", true],
		["Write|Edit|MultiEdit", "Write", true],
		["Write|Edit|MultiEdit", "MultiEdit", true],
		["Write|Edit|MultiEdit", "Bash", false],
		["Bash", "Bash", true],
		["bash", "Bash", true],
		["Bash", "Write", false],
	])("matcher=%j tool=%s → %s", (matcher, tool, expected) => {
		expect(matcherMatches(matcher, tool)).toBe(expected);
	});
});

describe("matchingGroups", () => {
	const groups = [{ matcher: "Write|Edit", hooks: [] }, { matcher: "Bash", hooks: [] }, { hooks: [] }];

	it.each([
		["Write", 2],
		["Bash", 2],
		["Read", 1],
	])("tool=%s → %d matching groups", (tool, count) => {
		expect(matchingGroups(groups, tool)).toHaveLength(count);
	});
});

describe("subagent lifecycle compatibility", () => {
	it("does not register a fake agent_start → SubagentStart bridge", () => {
		expect(handlers.has("agent_start")).toBe(false);
	});

	it("does not bundle dead SubagentStart/SubagentStop defaults", () => {
		const hooks = JSON.parse(runnerFixtureConfig).hooks;
		expect(hooks.SubagentStart).toBeUndefined();
		expect(hooks.SubagentStop).toBeUndefined();
	});
});

// ---------------------------------------------------------------------------
// tool_call → PreToolUse
// ---------------------------------------------------------------------------

describe("tool_call → PreToolUse", () => {
	const handler = handlers.get("tool_call") as EventHandler;
	const sessionStart = handlers.get("session_start") as EventHandler;

	it("blocks when exit code 2", async () => {
		execQueue.push({ exitCode: 2, stdout: "", stderr: "Protected file: .env" });
		const result = await handler(
			{
				toolName: "write",
				input: { file_path: "/home/user/.env" },
				toolCallId: "tc1",
			},
			makeCtx(),
		);
		expect(result).toEqual({ block: true, reason: "Protected file: .env" });
	});

	it("blocks when hook returns JSON deny on exit 0", async () => {
		execQueue.push({
			exitCode: 0,
			stdout: JSON.stringify({
				hookSpecificOutput: {
					hookEventName: "PreToolUse",
					permissionDecision: "deny",
					permissionDecisionReason: "blocked from JSON",
				},
			}),
			stderr: "",
		});
		const result = await handler(
			{
				toolName: "bash",
				input: { command: "rm -rf /tmp" },
				toolCallId: "tc-json-deny",
			},
			makeCtx(),
		);
		expect(result).toEqual({ block: true, reason: "blocked from JSON" });
	});

	it("applies updatedInput from JSON output", async () => {
		execQueue.push({
			exitCode: 0,
			stdout: JSON.stringify({
				hookSpecificOutput: {
					hookEventName: "PreToolUse",
					permissionDecision: "allow",
					updatedInput: { command: "echo sanitized" },
				},
			}),
			stderr: "",
		});
		const event = {
			toolName: "bash",
			input: { command: "rm -rf /tmp" },
			toolCallId: "tc-json-update",
		};
		const result = await handler(event, makeCtx());
		expect(result).toBeUndefined();
		expect(event.input.command).toBe("echo sanitized");
	});

	it("blocks when hook returns JSON ask decision", async () => {
		execQueue.push({
			exitCode: 0,
			stdout: JSON.stringify({
				hookSpecificOutput: {
					hookEventName: "PreToolUse",
					permissionDecision: "ask",
					permissionDecisionReason: "needs explicit confirmation",
				},
			}),
			stderr: "",
		});
		const result = await handler(
			{
				toolName: "bash",
				input: { command: "rm -rf /tmp" },
				toolCallId: "tc-json-ask",
			},
			makeCtx(),
		);
		expect(result).toEqual({
			block: true,
			reason: "needs explicit confirmation",
		});
	});

	it("puts CC tool name and event name in stdin JSON", async () => {
		execQueue.push({ exitCode: 0, stdout: "", stderr: "" });
		await handler({ toolName: "bash", input: { command: "echo hi" }, toolCallId: "tc5" }, makeCtx());
		const stdin = JSON.parse(capturedStdin);
		expect(stdin.tool_name).toBe("Bash");
		expect(stdin.hook_event_name).toBe("PreToolUse");
		expect(stdin.cwd).toBe("/workspace");
		expect(stdin.session_id).toBe("sess-test");
	});

	it("loads project .pi/hooks.json in direct-map form", async () => {
		settingsFiles.set(
			"/workspace/.pi/hooks.json",
			JSON.stringify({
				PreToolUse: [
					{
						matcher: "Bash",
						hooks: [{ type: "command", command: "echo project-hooks-json" }],
					},
				],
			}),
		);
		await sessionStart({ reason: "startup" }, makeCtx());
		await handler(
			{
				toolName: "bash",
				input: { command: "echo hi" },
				toolCallId: "tc-hooks-json",
			},
			makeCtx(),
		);
		expect(capturedCommands.some((cmd) => cmd.includes("echo project-hooks-json"))).toBe(true);
	});

	it("loads project .pi/hooks.json in nested hooks form", async () => {
		settingsFiles.set(
			"/workspace/.pi/hooks.json",
			JSON.stringify({
				hooks: {
					PreToolUse: [
						{
							matcher: "Bash",
							hooks: [{ type: "command", command: "echo nested-hooks-json" }],
						},
					],
				},
			}),
		);
		await sessionStart({ reason: "startup" }, makeCtx());
		await handler(
			{
				toolName: "bash",
				input: { command: "echo hi" },
				toolCallId: "tc-hooks-json-nested",
			},
			makeCtx(),
		);
		expect(capturedCommands.some((cmd) => cmd.includes("echo nested-hooks-json"))).toBe(true);
	});

	it("uses PI_CODING_AGENT_DIR for global hooks config", async () => {
		process.env.PI_CODING_AGENT_DIR = "/custom-pi-agent";
		settingsFiles.set(
			"/custom-pi-agent/hooks.json",
			JSON.stringify({
				PreToolUse: [
					{
						matcher: "Bash",
						hooks: [{ type: "command", command: "echo custom-agent-dir-hook" }],
					},
				],
			}),
		);
		await sessionStart({ reason: "startup" }, makeCtx());
		await handler(
			{
				toolName: "bash",
				input: { command: "echo hi" },
				toolCallId: "tc-global-hooks-json",
			},
			makeCtx(),
		);
		expect(capturedCommands.some((cmd) => cmd.includes("echo custom-agent-dir-hook"))).toBe(true);
	});

	it("runs bundled ExitPlanMode revdiff hook through synthetic PreToolUse", async () => {
		execQueue.push({
			exitCode: 0,
			stdout: JSON.stringify({
				hookSpecificOutput: {
					hookEventName: "PreToolUse",
					permissionDecision: "allow",
				},
			}),
			stderr: "",
		});
		const response = await new Promise<any>((resolve) => {
			const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
			bus({
				hookEventName: "PreToolUse",
				ccToolName: "ExitPlanMode",
				stdin: {
					session_id: "sess",
					cwd: "/workspace",
					hook_event_name: "PreToolUse",
					tool_name: "ExitPlanMode",
					tool_use_id: "plan-exit-test",
					tool_input: { plan: "Plan:\n1. Do the thing" },
				},
				onResult: resolve,
			});
		});
		expect(response.blocked).toBe(false);
		expect(capturedCommands.some((cmd) => cmd.includes("custom-plan-review.py"))).toBe(true);
		expect(capturedCommands.some((cmd) => cmd.includes("${PI_HOOKS_DIR}"))).toBe(false);
	});
});

// ---------------------------------------------------------------------------
// /hooks command
// ---------------------------------------------------------------------------

describe("/hooks command", () => {
	it("shows active hooks summary", async () => {
		const ctx = makeCtx({ select: "Show active hooks" });
		await commands.get("hooks")!.handler("", ctx);
		expect(ctx.ui.notify).toHaveBeenCalledWith(expect.stringContaining("PreToolUse"), "info");
	});

	it("toggles bundled hooks off and reloads config", async () => {
		const ctx = makeCtx({ select: "Disable bundled hooks (project)" });
		await commands.get("hooks")!.handler("", ctx);
		const written = JSON.parse(settingsFiles.get("/workspace/.pi/hooks.json") ?? "{}");
		expect(written.hookRunner.disableBundledHooks).toBe(true);

		const toolCall = handlers.get("tool_call") as EventHandler;
		await toolCall(
			{
				toolName: "bash",
				input: { command: "echo hi" },
				toolCallId: "tc-disabled-hooks",
			},
			makeCtx(),
		);
		expect(capturedCommands).toHaveLength(0);
	});

	it("edits project hooks config and reloads it", async () => {
		const ctx = makeCtx({
			select: "Edit project hooks (.pi/hooks.json)",
			editor: JSON.stringify({
				PreToolUse: [
					{
						matcher: "Bash",
						hooks: [{ type: "command", command: "echo edited-hooks" }],
					},
				],
			}),
		});
		await commands.get("hooks")!.handler("", ctx);
		expect(ctx.ui.notify).toHaveBeenCalledWith("Updated project hooks.json", "info");

		const toolCall = handlers.get("tool_call") as EventHandler;
		await toolCall(
			{
				toolName: "bash",
				input: { command: "echo hi" },
				toolCallId: "tc-edited-hooks",
			},
			makeCtx(),
		);
		expect(capturedCommands.some((cmd) => cmd.includes("echo edited-hooks"))).toBe(true);
	});

	it("Show active hooks lists source and disabled markers", async () => {
		settingsFiles.set("/workspace/.pi/hooks.json", JSON.stringify({ hookRunner: { disabledHooks: ["git-guardrails.sh"] } }));
		const ctx = makeCtx({ select: "Show active hooks" });
		await commands.get("hooks")!.handler("", ctx);
		const summary = (ctx.ui.notify as any).mock.calls.at(-1)?.[0] ?? "";
		expect(summary).toContain("(bundled)");
		expect(summary).toContain("git-guardrails.sh");
		expect(summary).toContain("(disabled)");
	});

	it("disabledHooks list prevents the hook from running", async () => {
		settingsFiles.set("/workspace/.pi/hooks.json", JSON.stringify({ hookRunner: { disabledHooks: ["git-guardrails.sh"] } }));
		const sessionStart = handlers.get("session_start") as EventHandler;
		await sessionStart({ reason: "new" }, makeCtx());
		capturedCommands.length = 0;
		const toolCall = handlers.get("tool_call") as EventHandler;
		await toolCall(
			{
				toolName: "bash",
				input: { command: "rm -rf /" },
				toolCallId: "tc-disabled-entry",
			},
			makeCtx(),
		);
		expect(capturedCommands.some((cmd) => cmd.includes("git-guardrails.sh"))).toBe(false);
	});
});

// ---------------------------------------------------------------------------
// input → UserPromptExpansion
// ---------------------------------------------------------------------------

describe("input → UserPromptExpansion", () => {
	const handler = handlers.get("input") as EventHandler;

	it("does nothing when no UserPromptExpansion hooks configured", async () => {
		const ctx = makeCtx();
		const result = await handler({ text: "/revdiff", source: "interactive" }, ctx);
		expect(result).toBeUndefined();
	});

	it("does not invoke user prompt hooks for a custom-triggered run", async () => {
		settingsFiles.set(bundledHooksConfigPath, JSON.stringify({ hooks: { UserPromptSubmit: [{ hooks: [{ type: "command", command: "prompt-hook" }] }] } }));
		const beforeAgentStart = handlers.get("before_agent_start") as EventHandler;
		const before = capturedCommands.length;
		await beforeAgentStart({ messageType: "custom", message: { content: "test" } }, makeCtx());
		expect(capturedCommands.length).toBe(before);
	});

	it("stores non-JSON stdout as extra context for next turn", async () => {
		settingsFiles.set(
			bundledHooksConfigPath,
			JSON.stringify({
				hooks: {
					UserPromptExpansion: [{ hooks: [{ type: "command", command: "custom-expansion" }] }],
				},
			}),
		);
		execQueue.push({
			exitCode: 0,
			stdout: "hook context from expansion",
			stderr: "",
		});
		execQueue.push({ exitCode: 0, stdout: "", stderr: "" });
		await handler({ text: "/skill:abc", source: "interactive" }, makeCtx());
		const beforeAgentStart = handlers.get("before_agent_start") as EventHandler;
		const result = (await beforeAgentStart({ prompt: "test" }, makeCtx())) as any;
		expect(result.message.content[0].text).toContain("hook context from expansion");
	});
});

// ---------------------------------------------------------------------------
// turn_end → PostToolBatch
// ---------------------------------------------------------------------------

describe("turn_end → PostToolBatch", () => {
	const handler = handlers.get("turn_end") as EventHandler;

	it("does not inspect tool payloads when no matching hooks exist", async () => {
		const input = Object.defineProperty({}, "large", {
			enumerable: true,
			get() {
				throw new Error("unused input inspected");
			},
		});
		const content = [
			{
				type: "text",
				get text() {
					throw new Error("unused output inspected");
				},
			},
		];
		const ctx = makeCtx({ idle: false });
		await (handlers.get("tool_call") as EventHandler)({ toolName: "read", input, toolCallId: "unused" }, ctx);
		await (handlers.get("tool_result") as EventHandler)({ toolName: "read", input, toolCallId: "unused", content, isError: false }, ctx);
		await handler({ toolResults: [{ toolName: "read", toolCallId: "unused", content, isError: false }] }, ctx);
		expect(capturedCommands).toEqual([]);
	});

	it("runs without errors when no PostToolBatch hooks configured", async () => {
		const result = await handler(
			{
				toolResults: [
					{
						toolCallId: "t1",
						toolName: "read",
						isError: false,
						content: [{ type: "text", text: "abc" }],
					},
				],
			},
			makeCtx({ idle: false }),
		);
		expect(result).toBeUndefined();
	});

	it("includes original tool_input in PostToolBatch payload", async () => {
		settingsFiles.set(
			"/workspace/.pi/settings.json",
			JSON.stringify({
				hooks: {
					PostToolBatch: [{ hooks: [{ type: "command", command: "batch-hook" }] }],
				},
			}),
		);

		const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
		await new Promise((resolve) => {
			bus({
				hookEventName: "ConfigChange",
				stdin: {
					session_id: "sess",
					cwd: "/workspace",
					hook_event_name: "ConfigChange",
					source: "project_settings",
					file_path: "/workspace/.pi/settings.json",
				},
				onResult: resolve,
			});
		});

		const toolCall = handlers.get("tool_call") as EventHandler;
		await toolCall({ toolName: "read", input: { path: "src/a.ts" }, toolCallId: "t1" }, makeCtx({ idle: false }));

		execQueue.push({ exitCode: 0, stdout: "", stderr: "" });
		await handler(
			{
				toolResults: [
					{
						toolCallId: "t1",
						toolName: "read",
						isError: false,
						content: [{ type: "text", text: "abc" }],
					},
				],
			},
			makeCtx({ idle: false }),
		);

		const stdin = JSON.parse(capturedStdin);
		expect(stdin.hook_event_name).toBe("PostToolBatch");
		expect(stdin.tool_calls[0].tool_input).toEqual({ path: "src/a.ts" });
	});
});

// ---------------------------------------------------------------------------
// synthetic invoke bridge
// ---------------------------------------------------------------------------

describe("synthetic invoke bridge", () => {
	it("supports synthetic PreToolUse for CC-style tool names", async () => {
		execQueue.push({ exitCode: 2, stdout: "", stderr: "annotate and revise" });

		const response = await new Promise<any>((resolve) => {
			const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
			bus({
				hookEventName: "PreToolUse",
				ccToolName: "Bash",
				stdin: {
					session_id: "sess",
					cwd: "/workspace",
					hook_event_name: "PreToolUse",
					tool_name: "Bash",
					tool_use_id: "x1",
					tool_input: { command: "rm -rf /tmp" },
				},
				onResult: resolve,
			});
		});

		expect(response.blocked).toBe(true);
		expect(response.reason).toContain("annotate");
	});

	it("accepts synthetic ConfigChange events as first-class", async () => {
		const response = await new Promise<any>((resolve) => {
			const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
			bus({
				hookEventName: "ConfigChange",
				stdin: {
					session_id: "sess",
					cwd: "/workspace",
					hook_event_name: "ConfigChange",
					source: "project_settings",
					file_path: "/workspace/.pi/settings.json",
				},
				onResult: resolve,
			});
		});

		expect(response.blocked).toBe(false);
		expect(response.reason).toBeUndefined();
	});

	it("rejects invalid synthetic payload", async () => {
		const response = await new Promise<any>((resolve) => {
			const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
			bus({
				hookEventName: "ConfigChange",
				stdin: null,
				onResult: resolve,
			});
		});
		expect(response.blocked).toBe(true);
		expect(response.reason).toContain("invalid synthetic hook payload");
	});

	it("rejects unsupported synthetic hook events", async () => {
		const response = await new Promise<any>((resolve) => {
			const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
			bus({
				hookEventName: "TotallyUnknownEvent",
				stdin: {
					session_id: "sess",
					cwd: "/workspace",
					hook_event_name: "TotallyUnknownEvent",
				},
				onResult: resolve,
			});
		});
		expect(response.blocked).toBe(true);
		expect(response.reason).toContain("unsupported synthetic hook event");
	});

	it("still calls onResult with the non-blocking default when the bridge throws before responding", async () => {
		// A circular-reference stdin payload blows up JSON.stringify deep inside
		// the async IIFE, after the isRecord/isHookEventName guards have already
		// passed. Without a try/catch around the IIFE body this throw leaves the
		// caller's onResult uncalled, hanging the synthetic-hook caller until its
		// own outer timeout (up to 30 minutes on the plan-mode path).
		const circularStdin: Record<string, unknown> = {
			session_id: "sess",
			cwd: "/workspace",
			hook_event_name: "ConfigChange",
		};
		circularStdin.self = circularStdin;

		const errorSpy = spyOn(console, "error").mockImplementation(() => {});
		try {
			const response = await new Promise<any>((resolve) => {
				const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
				bus({
					hookEventName: "ConfigChange",
					stdin: circularStdin,
					onResult: resolve,
				});
			});
			expect(response).toEqual({ blocked: false });
			expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("[hook-runner] synthetic hook bridge threw"));
		} finally {
			errorSpy.mockRestore();
		}
	});

	it("still calls onResult exactly once with the non-blocking default when a blocking PreToolUse invoke throws before responding", async () => {
		// The test above only proves fail-open for ConfigChange, a non-blocking
		// event where {blocked: false} is also the pre-existing default. PreToolUse
		// is a blocking event type: if the bridge ever failed closed here, or
		// called onResult more than once, a real tool-call caller would hang or
		// double-resolve. This locks the documented fail-open decision for the
		// case that actually matters.
		const circularStdin: Record<string, unknown> = {
			session_id: "sess",
			cwd: "/workspace",
			hook_event_name: "PreToolUse",
			tool_name: "Bash",
			tool_use_id: "x1",
			tool_input: { command: "ls" },
		};
		circularStdin.self = circularStdin;

		const calls: unknown[] = [];
		const errorSpy = spyOn(console, "error").mockImplementation(() => {});
		try {
			const response = await new Promise<any>((resolve) => {
				const bus = busHandlers.get(HOOK_RUNNER_INVOKE_CHANNEL)!;
				bus({
					hookEventName: "PreToolUse",
					ccToolName: "Bash",
					stdin: circularStdin,
					onResult: (result: unknown) => {
						calls.push(result);
						resolve(result);
					},
				});
			});
			expect(response).toEqual({ blocked: false });
			expect(calls).toHaveLength(1);
			expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("[hook-runner] synthetic hook bridge threw"));
		} finally {
			errorSpy.mockRestore();
		}
	});
});

describe("settlement and session lifecycle", () => {
	it("does not notify at agent_end before a continuation has settled", async () => {
		await handlers.get("agent_end")!({ messages: [] }, makeCtx());
		expect(capturedCommands.some((command) => command.includes("notify.sh"))).toBe(false);
		await handlers.get("agent_settled")!({}, makeCtx());
		expect(capturedCommands.filter((command) => command.includes("notify.sh"))).toHaveLength(1);
		expect(JSON.parse(capturedStdin)).toMatchObject({ notification_type: "idle_prompt", message: "Ready for input" });
	});

	it.each(["manual", "threshold", "overflow"])("passes %s as the real pre/post compaction reason", async (reason) => {
		settingsFiles.set(
			bundledHooksConfigPath,
			JSON.stringify({
				hooks: {
					PreCompact: [{ hooks: [{ type: "command", command: "echo pre" }] }],
					PostCompact: [{ hooks: [{ type: "command", command: "echo post" }] }],
				},
			}),
		);
		await handlers.get("session_before_compact")!({ reason }, makeCtx());
		expect(JSON.parse(capturedStdin).trigger).toBe(reason);
		await handlers.get("session_compact")!({ reason, fromExtension: reason !== "manual" }, makeCtx());
		expect(JSON.parse(capturedStdin).trigger).toBe(reason);
	});

	it("dispatches async SessionEnd through an independent, bounded supervisor", async () => {
		settingsFiles.set(
			bundledHooksConfigPath,
			JSON.stringify({
				hooks: {
					SessionEnd: [{ hooks: [{ type: "command", command: "echo end", timeout: 5, async: true }] }],
				},
			}),
		);
		await handlers.get("session_shutdown")!({ reason: "reload" }, makeCtx());
		expect(capturedExecutables.at(-1)).toBe("node");
		expect(capturedSpawnOptions.at(-1)).toMatchObject({ detached: true, stdio: ["pipe", "ignore", "ignore"] });
		const payload = JSON.parse(capturedStdin);
		expect(payload).toMatchObject({ command: "echo end", timeoutMs: 5000 });
		expect(JSON.parse(payload.stdinJson)).toMatchObject({ hook_event_name: "SessionEnd", end_reason: "reload" });
	});

	it.each([0, -1, Infinity, 2 ** 31 / 1000])("does not launch async shutdown hooks with invalid timer %s", async (timeout) => {
		const { runShutdownHookAsync } = await import("../../../src/plugins/pi/extensions/extensions/hook-runner/dispatch.ts");
		runShutdownHookAsync({ config: { type: "command", command: "echo end", timeout }, eventName: "SessionEnd", source: "bundled", disabled: false }, "{}");
		expect(capturedCommands).toEqual([]);
	});

	it("awaits synchronous SessionEnd normally", async () => {
		settingsFiles.set(
			bundledHooksConfigPath,
			JSON.stringify({
				hooks: {
					SessionEnd: [{ hooks: [{ type: "command", command: "echo end", timeout: 5 }] }],
				},
			}),
		);
		await handlers.get("session_shutdown")!({ reason: "quit" }, makeCtx());
		expect(capturedCommands.at(-1)).toBe("-c echo end");
		expect(JSON.parse(capturedStdin)).toMatchObject({ hook_event_name: "SessionEnd", end_reason: "quit" });
	});
});

describe("agent_end → StopFailure", () => {
	const handler = handlers.get("agent_end") as EventHandler;

	it("handles assistant error stopReason without crashing", async () => {
		const result = await handler(
			{
				messages: [
					{
						role: "assistant",
						stopReason: "error",
						errorMessage: "API Error: test",
						content: [{ type: "text", text: "API Error: test" }],
					},
				],
			},
			makeCtx(),
		);
		expect(result).toBeUndefined();
	});
});

describe("advisory hook feedback", () => {
	it("shows successful Stop diagnostics without scheduling an agent turn", async () => {
		const ctx = makeCtx();
		execQueue.push({ exitCode: 0, stdout: "", stderr: "Tests incomplete: environment missing" });
		await handlers.get("agent_end")!({ messages: [] }, ctx);
		expect(ctx.ui.notify).toHaveBeenCalledWith(expect.stringContaining("environment missing"), "info");
		expect(fakePi.sendUserMessage).not.toHaveBeenCalled();
	});

	it("reports a Stop launch failure without treating it as hook-authored feedback", async () => {
		const ctx = makeCtx();
		execQueue.push({ exitCode: 0, stdout: "", stderr: "", spawnError: "spawn bash ENOENT" });
		await handlers.get("agent_end")!({ messages: [] }, ctx);
		expect(ctx.ui.notify).toHaveBeenCalledWith(expect.stringContaining("ENOENT"), "error");
		expect(fakePi.sendUserMessage).not.toHaveBeenCalled();
	});

	it("preserves explicit exit-2 Stop decisions in user-configured hooks", async () => {
		const ctx = makeCtx();
		execQueue.push({ exitCode: 2, stdout: "", stderr: "User requested continuation" });
		await handlers.get("agent_end")!({ messages: [] }, ctx);
		expect(fakePi.sendUserMessage).toHaveBeenCalledWith("User requested continuation");
	});

	it("still blocks pre-tool actions when the safety hook cannot launch", async () => {
		execQueue.push({ exitCode: 0, stdout: "", stderr: "", spawnError: "spawn bash ENOENT" });
		const result = await handlers.get("tool_call")!({ toolName: "write", input: { path: "server.key" }, toolCallId: "safety" }, makeCtx());
		expect(result).toMatchObject({ block: true, reason: expect.stringContaining("ENOENT") });
	});
});

it("a broken diagnostic UI cannot bypass a later authored expansion deny", async () => {
	settingsFiles.set(
		bundledHooksConfigPath,
		JSON.stringify({
			hooks: {
				UserPromptExpansion: [
					{
						hooks: [
							{ type: "command", command: "first" },
							{ type: "command", command: "second" },
						],
					},
				],
			},
		}),
	);
	const ctx = makeCtx();
	ctx.ui.notify.mockImplementation(() => {
		throw new Error("stale UI");
	});
	execQueue.push({ exitCode: 0, stdout: "", stderr: "", spawnError: "spawn failed" });
	execQueue.push({ exitCode: 2, stdout: "", stderr: "explicit expansion deny" });
	const result = await handlers.get("input")!({ text: "/skill:demo", source: "interactive" }, ctx);
	expect(result).toEqual({ action: "handled" });
	expect(capturedCommands).toHaveLength(2);
});

it("bounded Stop diagnostics retain the final outcome without terminal controls", async () => {
	const ctx = makeCtx();
	execQueue.push({ exitCode: 0, stdout: "", stderr: `\x1b[31m${"diagnostic\n".repeat(1000)}FINAL: incomplete\x1b[0m` });
	await handlers.get("agent_end")!({ messages: [] }, ctx);
	expect(ctx.ui.notify).toHaveBeenCalledWith(expect.stringContaining("FINAL: incomplete"), "info");
	const message = ctx.ui.notify.mock.calls[0]?.[0];
	expect(typeof message).toBe("string");
	if (typeof message === "string") {
		expect(message.length).toBeLessThanOrEqual(2000);
		expect(message.includes("\x1b")).toBe(false);
	}
	expect(fakePi.sendUserMessage).not.toHaveBeenCalled();
});
