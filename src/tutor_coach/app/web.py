"""tutor-coach web app (slices S1–S2): the tutor takes an assessment, the expert reviews profiles.

Run:  uv run tutor-coach-app          (http://127.0.0.1:8501)
Server-rendered FastAPI + Jinja2; every answer goes through tutor_coach.pipeline.run_drill (see service.py).
The explanation grader's and the reply scorer's rationales are rendered on expert pages only.
"""

from __future__ import annotations

import base64
import os
import re
import secrets
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from tutor_coach.components.feedback_generator import solution_lines
from tutor_coach.components.profile_aggregator import REPLY_WEAKNESS_OF, WEAK_REPLY_LABEL
from tutor_coach.llm import CONFIG
from tutor_coach.taxonomy import (
    DIAGNOSIS_WEAKNESSES,
    NO_WEAKNESS,
    REPLY_DIMENSIONS,
    REPLY_WEAKNESSES,
    ProfileFlag,
)

from . import eval_profiles, presentation
from .service import FULL_LENGTH, LENGTHS, Assessments, FlowError, weakness
from .store import Store

HERE = Path(__file__).parent


STEP_QUOTE = re.compile(r'^(?P<label>Step \d+:) "(?P<text>.*)"$')


def _unquote(text: str) -> str:
    """Drop the generator's outer straight quotes; the template sets curly ones. Inner text is untouched."""
    return text[1:-1] if len(text) >= 2 and text[0] == text[-1] == '"' else text


def feedback_blocks(lines: list[str]) -> list[tuple[str, object]]:
    """Group feedback_generator lines for display: '- "…"' runs become a notes list, 'You wrote: "…"' a quote.
    Display only; the text itself is the generator's, unchanged apart from the outer quote marks."""
    out: list[tuple[str, object]] = []
    for line in lines:
        if line.startswith("- "):
            if out and out[-1][0] == "notes":
                out[-1][1].append(_unquote(line[2:]))
            else:
                out.append(("notes", [_unquote(line[2:])]))
        elif m := STEP_QUOTE.match(line):
            out.append(("stepquote", (m["label"], m["text"])))
        elif line.startswith("You wrote: "):
            out.append(("quote", _unquote(line.removeprefix("You wrote: "))))
        elif line.endswith(":") and len(line) < 40:
            out.append(("label", line))
        else:
            out.append(("p", line))
    return out


def rationale_text(profile: dict) -> str:
    """profile_aggregator's rationale with the weakness id shown by its display name."""
    top, text = profile["top_weakness"], profile["rationale"]
    return weakness(top).name + text[len(top):] if text.startswith(f"{top}:") else text


def create_app(store: Store | None = None, pool: dict[str, dict] | None = None) -> FastAPI:
    app = FastAPI(title="tutor-coach", docs_url=None, redoc_url=None, openapi_url=None)
    svc = Assessments(store or Store(), pool)
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.globals.update(weakness=weakness, NO_WEAKNESS=NO_WEAKNESS, FULL_LENGTH=FULL_LENGTH,
                                 LENGTHS=LENGTHS, DIAGNOSIS=DIAGNOSIS_WEAKNESSES, REPLY=REPLY_WEAKNESSES,
                                 REPLY_DIMENSIONS=REPLY_DIMENSIONS, REPLY_WEAKNESS_OF=REPLY_WEAKNESS_OF,
                                 WEAK_REPLY_LABEL=WEAK_REPLY_LABEL.value,
                                 BAR=CONFIG["profile"]["bar"], NEEDS_WORK_RATE=CONFIG["profile"]["needs_work_rate"],
                                 MIN_OCCURRENCES=CONFIG["profile"]["min_occurrences"],
                                 FLAG_TEXT=dict(zip(ProfileFlag, ["Needs work", "Fine", "Not enough evidence yet"], strict=True)),
                                 tutor_href=lambda aid: lambda pos: f"/a/{aid}/d/{pos}/feedback",
                                 expert_href=lambda aid: lambda pos: f"/expert/a/{aid}/d/{pos}")
    templates.env.filters.update(votes=lambda d: dict(Counter(d["teacher_steps"])), blocks=feedback_blocks,
                                 rationale_text=rationale_text, solution=solution_lines)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    password = os.getenv("TUTOR_COACH_PASSWORD")
    if password:  # hosted deployments: one shared password (HTTP Basic, any user name) in front of every page
        @app.middleware("http")
        async def require_password(request: Request, call_next):
            scheme, _, token = request.headers.get("authorization", "").partition(" ")
            try:
                given = base64.b64decode(token).decode("utf-8").partition(":")[2] if scheme.lower() == "basic" else ""
            except ValueError:
                given = ""
            if not secrets.compare_digest(given.encode(), password.encode()):
                return PlainTextResponse("Password required.", status_code=401,
                                         headers={"WWW-Authenticate": 'Basic realm="tutor-coach", charset="UTF-8"'})
            return await call_next(request)

    def page(request: Request, name: str, status_code: int = 200, **ctx) -> HTMLResponse:
        return templates.TemplateResponse(request, name, ctx, status_code=status_code)

    def go(url: str) -> RedirectResponse:
        return RedirectResponse(url, status_code=303)

    def drill_view(a: dict, position: int) -> dict:
        drill = svc.drill_at(a, position)
        done = svc.answered(a["id"])
        return {"a": a, "position": position, "drill": drill, "done": done,
                "row": done.get(drill["drill_id"]), "tutor": svc.store.tutor(a["tutor_id"])}

    # ---- tutor -------------------------------------------------------------------------------------------
    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return page(request, "home.html", section="tutor")

    @app.post("/start")
    def start(request: Request, name: str = Form(""), length: int = Form(FULL_LENGTH)):
        try:
            a = svc.start(name, length)
        except FlowError as e:
            return page(request, "home.html", 422, section="tutor", error=str(e), name=name)
        return go(f"/a/{a['id']}")

    @app.get("/a/{aid}")
    def resume(aid: int):
        a = svc.get(aid)
        nxt = svc.next_position(a)
        if nxt is not None:
            return go(f"/a/{aid}/d/{nxt}")
        svc.finish(aid)
        return go(f"/a/{aid}/profile")

    @app.get("/a/{aid}/d/{pos}", response_class=HTMLResponse)
    def drill(request: Request, aid: int, pos: int):
        v = drill_view(svc.get(aid), pos)
        if v["row"]:
            return go(f"/a/{aid}/d/{pos}/feedback")
        return page(request, "drill.html", section="tutor", **v)

    @app.post("/a/{aid}/d/{pos}")
    def submit(request: Request, aid: int, pos: int, step: int | None = Form(None), explanation: str = Form(""),
               reply: str = Form("")):
        try:
            if step is None:
                raise FlowError("Pick the first wrong step.")
            svc.submit(aid, pos, step, explanation, reply)
        except FlowError as e:
            v = drill_view(svc.get(aid), pos)
            if v["row"]:                          # double submit: the first one already landed
                return go(f"/a/{aid}/d/{pos}/feedback")
            return page(request, "drill.html", 422, section="tutor", error=str(e),
                        form={"step": step, "explanation": explanation, "reply": reply}, **v)
        except Exception as e:  # noqa: BLE001 -- grader or network failure: keep the text, store nothing
            v = drill_view(svc.get(aid), pos)
            return page(request, "drill.html", 503, section="tutor",
                        error=f"Grading failed ({type(e).__name__}); nothing was saved. Submit again.",
                        form={"step": step, "explanation": explanation, "reply": reply}, **v)
        return go(f"/a/{aid}/d/{pos}/feedback")

    @app.get("/a/{aid}/d/{pos}/feedback", response_class=HTMLResponse)
    def feedback(request: Request, aid: int, pos: int):
        a = svc.get(aid)
        v = drill_view(a, pos)
        if not v["row"]:
            return go(f"/a/{aid}/d/{pos}")
        return page(request, "feedback.html", section="tutor", next_position=svc.next_position(a), **v)

    @app.post("/a/{aid}/finish")
    def finish(aid: int):
        try:
            svc.finish(aid)
        except FlowError:
            return go(f"/a/{aid}")
        return go(f"/a/{aid}/profile")

    @app.get("/a/{aid}/profile", response_class=HTMLResponse)
    def tutor_profile(request: Request, aid: int):
        a = svc.get(aid)
        if a["status"] != "finished":
            return go(f"/a/{aid}")
        return page(request, "profile_tutor.html", section="tutor", a=a, profile=a["profile"],
                    done=svc.answered(aid), pool=svc.pool, tutor=svc.store.tutor(a["tutor_id"]))

    # ---- expert ------------------------------------------------------------------------------------------
    @app.get("/expert", response_class=HTMLResponse)
    def expert(request: Request):
        return page(request, "expert_list.html", section="expert", rows=svc.overview(),
                    test_profiles=list(eval_profiles.load().values()), flags=eval_profiles.flags)

    @app.get("/expert/test/{pid}", response_class=HTMLResponse)
    def expert_test_profile(request: Request, pid: str):
        p = eval_profiles.load().get(pid)
        if p is None:
            raise HTTPException(status_code=404, detail="No such test profile")
        shown = {**p["system"], "weaknesses": [w for w in p["system"]["weaknesses"] if w["opportunities"]]}
        return page(request, "expert_test_profile.html", section="expert", p=p, profile=shown,
                    system=eval_profiles.flags(p["system"]), human=eval_profiles.flags(p["human"]))

    @app.get("/expert/a/{aid}", response_class=HTMLResponse)
    def expert_profile(request: Request, aid: int):
        a = svc.get(aid)
        return page(request, "expert_profile.html", section="expert", a=a, profile=a["profile"],
                    tutor=svc.store.tutor(a["tutor_id"]), done=svc.answered(aid), pool=svc.pool,
                    history=svc.store.assessments(a["tutor_id"]))

    @app.get("/expert/a/{aid}/d/{pos}", response_class=HTMLResponse)
    def expert_drill(request: Request, aid: int, pos: int):
        a = svc.get(aid)
        v = drill_view(a, pos)
        return page(request, "expert_drill.html", section="expert", **v)

    # ---- presentation (course demo): the project on one page, read from the repo's own files ----------------
    @app.get("/presentation", response_class=HTMLResponse)
    def presentation_page(request: Request):
        return page(request, "presentation.html", section="presentation", **presentation.context())

    @app.exception_handler(FlowError)
    def flow_error(request: Request, exc: FlowError):
        return page(request, "error.html", 404, section=None, error=str(exc))

    return app


def main() -> None:
    import uvicorn
    uvicorn.run("tutor_coach.app.web:create_app", factory=True, host=os.getenv("HOST", "127.0.0.1"),
                port=int(os.getenv("PORT", "8501")), reload=False)
