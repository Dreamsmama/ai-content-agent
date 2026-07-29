"""
LangGraph Content Workflow

选题线：topic → script → cover
视频线：ASR → alignment → subtitles → cover → review
"""
from __future__ import annotations

from typing import TypedDict, Optional, Any
from langgraph.graph import StateGraph, END

from .topic_agent import run_topic_agent
from .script_agent import run_script_agent
from .review_agent import run_review_agent
from .alignment_agent import run_alignment_agent
from .subtitle_agent import run_subtitle_agent
from app.services.whisper_service import transcribe_with_segments


class ContentWorkflowState(TypedDict, total=False):
    # Inputs
    topic_count: int
    topic_keywords: Optional[list[str]]
    selected_topic_title: Optional[str]
    video_file_path: Optional[str]
    original_script: Optional[str]
    transcript: Optional[str]
    asr_segments: list[dict[str, Any]]

    # Outputs
    topics: list[dict[str, Any]]
    scripts: dict[str, str]
    covers: list[dict[str, Any]]
    aligned_text: Optional[str]
    subtitle_srt: Optional[str]
    subtitle_ass: Optional[str]
    keywords: list[str]
    review_result: dict[str, Any]

    current_step: str
    error: Optional[str]


async def node_topics(state: ContentWorkflowState) -> ContentWorkflowState:
    try:
        topics = await run_topic_agent(
            count=state.get("topic_count", 5),
            keywords=state.get("topic_keywords"),
        )
        return {**state, "topics": [t.model_dump() for t in topics], "current_step": "topics_done"}
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_scripts(state: ContentWorkflowState) -> ContentWorkflowState:
    title = state.get("selected_topic_title")
    if not title and state.get("topics"):
        title = state["topics"][0]["title"]
    if not title:
        return {**state, "error": "No topic title for script generation", "current_step": "error"}
    try:
        scripts = await run_script_agent(topic_title=title)
        return {**state, "scripts": scripts, "current_step": "scripts_done"}
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_asr(state: ContentWorkflowState) -> ContentWorkflowState:
    path = state.get("video_file_path")
    if not path:
        return {**state, "current_step": "asr_skipped"}
    try:
        result = await transcribe_with_segments(path)
        return {
            **state,
            "transcript": result.get("text"),
            "asr_segments": result.get("segments") or [],
            "current_step": "asr_done",
        }
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_align(state: ContentWorkflowState) -> ContentWorkflowState:
    if not state.get("video_file_path"):
        return {**state, "current_step": "align_skipped"}
    try:
        alignment = await run_alignment_agent(
            original_script=state.get("original_script"),
            asr_segments=state.get("asr_segments") or [],
            asr_text=state.get("transcript"),
        )
        return {
            **state,
            "aligned_text": alignment.get("aligned_text"),
            "asr_segments": alignment.get("cues") or state.get("asr_segments") or [],
            "current_step": "align_done",
        }
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_subtitles(state: ContentWorkflowState) -> ContentWorkflowState:
    if not state.get("video_file_path"):
        return {**state, "current_step": "subtitles_skipped"}
    try:
        cues = state.get("asr_segments") or []
        script = state.get("aligned_text") or state.get("original_script") or ""
        result = await run_subtitle_agent(cues=cues, script=script)
        return {
            **state,
            "subtitle_srt": result.get("srt"),
            "subtitle_ass": result.get("ass"),
            "keywords": result.get("keywords") or [],
            "current_step": "subtitles_done",
        }
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_covers(state: ContentWorkflowState) -> ContentWorkflowState:
    title = state.get("selected_topic_title") or (
        state["topics"][0]["title"] if state.get("topics") else ""
    )
    preview = (
        state.get("aligned_text")
        or state.get("original_script")
        or (state.get("scripts") or {}).get("short_script", "")
    )
    try:
        from app.services.cover_image_service import generate_cover_for_topic
        cover = await generate_cover_for_topic(
            topic_title=title,
            script_preview=preview,
        )
        return {**state, "covers": [cover], "current_step": "covers_done"}
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


async def node_review(state: ContentWorkflowState) -> ContentWorkflowState:
    file_path = state.get("video_file_path")
    if not file_path:
        return {**state, "current_step": "review_skipped"}
    try:
        result = await run_review_agent(
            file_path=file_path,
            transcript=state.get("aligned_text") or state.get("transcript"),
            original_script=state.get("original_script"),
            has_generated_subtitle=bool(state.get("subtitle_srt")),
        )
        return {**state, "review_result": result.model_dump(), "current_step": "review_done"}
    except Exception as e:
        return {**state, "error": str(e), "current_step": "error"}


def _ok(state: ContentWorkflowState) -> str:
    return "end" if state.get("error") else "continue"


def _after_covers(state: ContentWorkflowState) -> str:
    if state.get("error"):
        return "end"
    return "review" if state.get("video_file_path") else "end"


def build_workflow() -> Any:
    """选题线工作流（无视频时）。"""
    g = StateGraph(ContentWorkflowState)
    g.add_node("gen_topics", node_topics)
    g.add_node("gen_scripts", node_scripts)
    g.add_node("gen_covers", node_covers)
    g.add_node("run_review", node_review)

    g.set_entry_point("gen_topics")
    g.add_conditional_edges("gen_topics", _ok, {"continue": "gen_scripts", "end": END})
    g.add_conditional_edges("gen_scripts", _ok, {"continue": "gen_covers", "end": END})
    g.add_conditional_edges("gen_covers", _after_covers, {"review": "run_review", "end": END})
    g.add_edge("run_review", END)
    return g.compile()


def build_video_production_workflow() -> Any:
    """视频生产工作流：ASR → Align → Subtitles → Cover → Review。"""
    g = StateGraph(ContentWorkflowState)
    g.add_node("run_asr", node_asr)
    g.add_node("run_align", node_align)
    g.add_node("run_subtitles", node_subtitles)
    g.add_node("gen_covers", node_covers)
    g.add_node("run_review", node_review)

    g.set_entry_point("run_asr")
    g.add_conditional_edges("run_asr", _ok, {"continue": "run_align", "end": END})
    g.add_conditional_edges("run_align", _ok, {"continue": "run_subtitles", "end": END})
    g.add_conditional_edges("run_subtitles", _ok, {"continue": "gen_covers", "end": END})
    g.add_conditional_edges("gen_covers", _ok, {"continue": "run_review", "end": END})
    g.add_edge("run_review", END)
    return g.compile()


workflow = build_workflow()
video_production_workflow = build_video_production_workflow()
