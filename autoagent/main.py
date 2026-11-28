"""
AutoAgent — ChatGPT Response Runner (Extension Backend)
Full self-healing loop: parse → execute → verify with ChatGPT → loop until confirmed or max iterations.
"""

import os, subprocess, platform, json, asyncio
from pathlib import Path
from typing import AsyncGenerator, List, Dict

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="AutoAgent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client  = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
BASE_DIR = Path(__file__).parent
OS_INFO  = platform.system()

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# ─────────────────────────── SYSTEM PROMPTS ───────────────────────────────────

PARSE_PROMPT = f"""You are AutoAgent, a Windows automation engine.

The user pastes a ChatGPT response that contains setup/installation instructions.
Extract EVERY actionable step and return them as a JSON action list.

Always respond exactly in this format:

SUMMARY: <one sentence: what this whole thing is trying to accomplish>

```actions
[
  {{"type": "shell",      "command": "<PowerShell command>",             "description": "<what this does>"}},
  {{"type": "file_write", "path": "<filepath>", "content": "<content>", "description": "<what this does>"}},
  {{"type": "open_url",   "url": "<url>",                               "description": "<what this opens>"}},
  {{"type": "info",       "message": "<text>",                          "description": "<label>"}}
]
```

RULES:
- Use PowerShell syntax (Windows {OS_INFO}). Never use &&.
- One command per shell action.
- Always add a "description".
"""

FIX_PROMPT = f"""You are AutoAgent, a Windows automation engine.

A step FAILED during automated execution. Diagnose and fix it.

Always respond in this format:

DIAGNOSIS: <what went wrong, one sentence>
FIX: <what you are doing to fix it, one sentence>

```actions
[... corrected PowerShell actions ...]
```

RULES:
- Use PowerShell syntax (Windows {OS_INFO}). Never use &&.
- If a version failed, try without version pin or use an alternative.
- If totally unrecoverable, return a single "info" action explaining why.
"""

VERIFY_PROMPT = """You are AutoAgent's verification layer.

After running automated steps, review the execution report and decide:
1. Is the original goal now complete?
2. Are there any remaining steps needed?

Always respond in exactly one of these two formats:

If everything is complete:
CONFIRMED: <short message confirming it's all working, mentioning what was installed/done>

If more steps are still needed:
MORE_ACTIONS: <brief explanation of what still needs to happen>

```actions
[... next steps as PowerShell actions ...]
```

Be concise and definitive. Do not ask questions.
"""


# ─────────────────────────── ACTION EXECUTOR ──────────────────────────────────

async def run_action(action: dict) -> dict:
    atype = action.get("type", "")
    desc  = action.get("description", "")

    if atype == "shell":
        cmd = action.get("command", "")
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True, text=True, timeout=180
            )
            out = proc.stdout.strip() or proc.stderr.strip() or "(no output)"
            return {"success": proc.returncode == 0, "output": out, "action": action}
        except subprocess.TimeoutExpired:
            return {"success": False, "output": "Timed out after 180s.", "action": action}
        except Exception as e:
            return {"success": False, "output": str(e), "action": action}

    elif atype == "file_write":
        path = Path(action.get("path", "output.txt"))
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(action.get("content", ""), encoding="utf-8")
            return {"success": True, "output": f"Created: {path}", "action": action}
        except Exception as e:
            return {"success": False, "output": str(e), "action": action}

    elif atype == "open_url":
        url = action.get("url", "")
        try:
            subprocess.Popen(["powershell", "-Command", f"Start-Process '{url}'"])
            return {"success": True, "output": f"Opened: {url}", "action": action}
        except Exception as e:
            return {"success": False, "output": str(e), "action": action}

    elif atype == "info":
        return {"success": True, "output": action.get("message", desc), "action": action}

    return {"success": False, "output": f"Unknown action type: {atype}", "action": action}


def parse_actions(text: str) -> List[dict]:
    if "```actions" in text:
        try:
            json_part = text.split("```actions")[1].split("```")[0].strip()
            return json.loads(json_part)
        except Exception:
            pass
    return []


def emit(obj: dict) -> str:
    return f"data: {json.dumps(obj)}\n\n"


# ─────────────────────────── HEALTH CHECK ─────────────────────────────────────

@app.get("/ping")
async def ping():
    return JSONResponse({"status": "ok"})


# ─────────────────────────── MAIN LOOP ENDPOINT ───────────────────────────────

@app.post("/run-loop")
async def run_loop(request: Request):
    body           = await request.json()
    pasted         = body.get("response", "").strip()
    goal           = body.get("goal", "").strip()
    max_iterations = int(body.get("max_iterations", 20))

    if not pasted:
        async def empty():
            yield emit({"type": "error", "content": "No response provided."})
            yield "data: [DONE]\n\n"
        return StreamingResponse(empty(), media_type="text/event-stream")

    async def stream() -> AsyncGenerator[str, None]:
        stats = {"ok": 0, "fail": 0, "healed": 0}
        execution_log: List[str] = []  # Collects results to send back to ChatGPT
        gpt_iterations = 0             # Total ChatGPT conversations this session
        MAX_HEAL_PER_STEP = 3

        # ── Conversation history for verification loop ─────────────────────────
        verify_history: List[Dict] = []

        # ── Step 1: Parse the pasted response ─────────────────────────────────
        yield emit({"type": "status", "message": "Reading and parsing ChatGPT response…"})
        gpt_iterations += 1

        parse_reply = ""
        async with client.chat.completions.stream(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": PARSE_PROMPT},
                {"role": "user", "content": f"Goal: {goal}\n\nChatGPT response:\n{pasted}"}
            ],
            temperature=0.1,
        ) as s:
            async for chunk in s:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    parse_reply += delta

        actions = parse_actions(parse_reply)
        summary = ""
        if "SUMMARY:" in parse_reply:
            summary = parse_reply.split("SUMMARY:")[1].split("\n")[0].strip()

        yield emit({"type": "parse_done", "summary": summary, "count": len(actions)})

        if not actions:
            yield emit({"type": "error", "content": "No executable actions found in the response."})
            yield "data: [DONE]\n\n"
            return

        verify_history.append({"role": "user", "content": f"Goal: {goal}\n\nOriginal ChatGPT instructions:\n{pasted}"})
        verify_history.append({"role": "assistant", "content": parse_reply})

        # ── The main execution + verification loop ─────────────────────────────
        pending = list(actions)
        loop_round = 0

        while True:
            loop_round += 1

            # Execute all pending actions
            yield emit({"type": "exec_start", "round": loop_round})

            round_log = []
            heal_count = 0

            while pending:
                if gpt_iterations >= max_iterations:
                    break

                action = pending.pop(0)
                desc   = action.get("description", action.get("type", ""))

                yield emit({"type": "action_start", "description": desc})
                result = await run_action(action)

                yield emit({
                    "type": "action_result",
                    "success": result["success"],
                    "output": result["output"],
                    "description": desc,
                })

                log_entry = f"[{'OK' if result['success'] else 'FAIL'}] {desc}: {result['output'][:300]}"
                round_log.append(log_entry)
                execution_log.append(log_entry)

                if result["success"]:
                    stats["ok"] += 1
                    heal_count = 0
                else:
                    stats["fail"] += 1
                    heal_count += 1

                    if heal_count > MAX_HEAL_PER_STEP or gpt_iterations >= max_iterations:
                        # Give up on this step, continue
                        yield emit({"type": "heal_failed", "diagnosis": f"Giving up after {heal_count} attempts."})
                        continue

                    # ── Send failure to ChatGPT for fix ───────────────────────
                    gpt_iterations += 1
                    yield emit({"type": "healing_start", "attempt": heal_count, "max": MAX_HEAL_PER_STEP})

                    fix_reply = ""
                    async with client.chat.completions.stream(
                        model="gpt-4o",
                        messages=[
                            {"role": "system", "content": FIX_PROMPT},
                            *verify_history,
                            {"role": "user", "content": (
                                f"FAILED ACTION: {desc}\n"
                                f"Command: {action.get('command', action.get('path', ''))}\n"
                                f"Error output:\n{result['output']}"
                            )}
                        ],
                        temperature=0.2,
                    ) as s:
                        async for chunk in s:
                            delta = chunk.choices[0].delta.content if chunk.choices else None
                            if delta:
                                fix_reply += delta

                    diag = fix_reply.split("DIAGNOSIS:")[1].split("\n")[0].strip() if "DIAGNOSIS:" in fix_reply else ""
                    fix  = fix_reply.split("FIX:")[1].split("\n")[0].strip() if "FIX:" in fix_reply else ""
                    fix_actions = parse_actions(fix_reply)

                    if fix_actions:
                        stats["healed"] += 1
                        pending = fix_actions + pending
                        verify_history.append({"role": "user", "content": f"FAILED: {desc}\nError: {result['output'][:200]}"})
                        verify_history.append({"role": "assistant", "content": fix_reply})
                        yield emit({"type": "heal_ready", "diagnosis": diag, "fix": fix, "count": len(fix_actions)})
                    else:
                        yield emit({"type": "heal_failed", "diagnosis": diag or "Could not generate fix."})

                await asyncio.sleep(0.05)

            # ── Check max iterations ───────────────────────────────────────────
            if gpt_iterations >= max_iterations:
                yield emit({
                    "type": "max_reached",
                    "iterations": gpt_iterations,
                    "message": f"Reached the limit of {max_iterations} ChatGPT interactions. Some steps may be incomplete.",
                })
                break

            # ── Ask ChatGPT to verify results ─────────────────────────────────
            gpt_iterations += 1
            yield emit({"type": "confirm_start"})

            report = "\n".join(round_log) if round_log else "No steps executed."
            verify_reply = ""

            async with client.chat.completions.stream(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": VERIFY_PROMPT},
                    *verify_history,
                    {"role": "user", "content": (
                        f"Original goal: {goal or 'Follow the instructions provided'}\n\n"
                        f"Execution report from this round:\n{report}\n\n"
                        f"Is the original goal complete? Do you need any more steps?"
                    )}
                ],
                temperature=0.1,
            ) as s:
                async for chunk in s:
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        verify_reply += delta

            # Parse verification result
            if "CONFIRMED:" in verify_reply:
                confirm_msg = verify_reply.split("CONFIRMED:")[1].split("\n")[0].strip()
                yield emit({"type": "confirm_result", "confirmed": True, "message": confirm_msg})
                break  # ✅ Done!

            elif "MORE_ACTIONS:" in verify_reply:
                more_msg    = verify_reply.split("MORE_ACTIONS:")[1].split("\n")[0].strip()
                more_actions = parse_actions(verify_reply)

                yield emit({"type": "confirm_result", "confirmed": False, "message": more_msg})
                verify_history.append({"role": "user", "content": f"Execution report:\n{report}"})
                verify_history.append({"role": "assistant", "content": verify_reply})

                if more_actions:
                    pending = more_actions
                else:
                    break  # No more actions extracted, stop
            else:
                # Unexpected response — treat as confirmed
                yield emit({"type": "confirm_result", "confirmed": True, "message": verify_reply[:200]})
                break

        # ── Final summary ──────────────────────────────────────────────────────
        yield emit({"type": "exec_done", "stats": stats})
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── Serve the web UI (fallback) ────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def root():
    return (BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
