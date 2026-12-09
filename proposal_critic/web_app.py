from __future__ import annotations

import asyncio
import os
import hashlib
from pathlib import Path

import streamlit as st

from proposal_critic.backends import create_backend
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore
from proposal_critic.progress import run_turn
from proposal_critic.config import database_path, workspace_path
from proposal_critic.local_files import LocalFiles
from proposal_critic.plan import save_plan


st.set_page_config(page_title="ProposalCritic", page_icon="🔎", layout="wide")
st.title("ProposalCritic")
st.caption("一次推进一个关键问题，让科研与工程方案更清楚、可执行、可验证。")
st.caption("只有一个研究方向也可以开始：先查相关文献，一起收敛问题，再审查方案。检索仅发送公开主题关键词。")


def build_critic() -> ProposalCritic:
    return ProposalCritic(
        backend=create_backend('sdk'),
        store=SQLiteStore(database_path()),
    )


with st.sidebar:
    st.caption(f'工作目录：{workspace_path()}')
    st.caption('按需读取该目录的文件，正文会发送给配置的模型。')
    if st.button("开始新会话"):
        st.session_state.pop("critic_state", None)
        st.session_state.web_session_loaded = True
        st.rerun()

try:
    critic = build_critic()
except Exception as exc:
    st.error(f"无法初始化：{exc}")
    st.stop()

def review_with_progress(state, text, *, finalize=False, plan=False):
    status = st.status('正在准备审查', expanded=True)
    timer = status.empty()
    draft = st.empty()
    def update(label, elapsed, preview):
        timer.caption(f'{label} · 已用 {elapsed:.0f} 秒')
        if preview:
            draft.markdown(preview + '\n\n*正在生成，尚未完成校验与保存…*')
    async def execute():
        try:
            return await run_turn(critic, state, text, update, finalize=finalize, plan=plan)
        finally:
            client = getattr(critic.backend, 'client', None)
            if client:
                await client.close()
    try:
        result = asyncio.run(execute())
    except Exception:
        status.update(label='本轮未完成，已有记录保持不变', state='error')
        draft.empty()
        raise
    status.update(label='审查完成，已保存', state='complete', expanded=False)
    draft.markdown(result.user_message)
    return result


if not st.session_state.get('web_session_loaded'):
    session_id = os.getenv('PROPOSAL_CRITIC_SESSION')
    if session_id:
        restored = critic.store.load(session_id)
        if restored:
            st.session_state.critic_state = restored
            st.session_state.last_message = restored.history[-1].decision.user_message if restored.history else '请继续讨论。'
    st.session_state.web_session_loaded = True
state = st.session_state.get("critic_state")
if state and os.getenv('PROPOSAL_CRITIC_HANDOFF'):
    Path(os.environ['PROPOSAL_CRITIC_HANDOFF']).write_text(state.session_id)
with st.sidebar:
    sessions = critic.store.list_sessions()
    selected = st.selectbox("恢复已保存的讨论", [""] + [s.session_id for s in sessions],
                            format_func=lambda x: "选择会话" if not x else x[:12])
    if selected and st.button("恢复讨论"):
        restored = critic.store.load(selected)
        st.session_state.critic_state = restored
        st.session_state.last_message = restored.history[-1].decision.user_message if restored.history else "请补充方案。"
        st.rerun()

if state is None:
    local_path = st.text_input('或读取本地文件路径（相对于工作目录）', placeholder='docs/proposal.md')
    proposal = st.text_area("输入研究方向或完整方案", height=300, placeholder="例如：想做具身智能的安全泛化；也可以粘贴已有方案……")
    if st.button("开始讨论", type="primary"):
        try:
            if local_path.strip():
                proposal = LocalFiles(workspace_path()).read(local_path.strip()) + '\n' + proposal
            state = critic.new_state(proposal)
            decision = review_with_progress(state, proposal)
            st.session_state.critic_state = state
            st.session_state.last_message = decision.user_message
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
else:
    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("当前讨论")
        st.caption('当前阶段：' + ('研究探索' if state.workflow.value == 'explore' else '方案审查'))
        st.info(st.session_state.get("last_message", "请继续补充信息。"))
        st.write("**当前理解**")
        st.write(state.understanding)
        with st.expander("完整讨论记录"):
            for turn in state.history:
                st.markdown(f"**第 {turn.turn} 轮 · 用户**")
                st.write(turn.user_input)
                st.markdown("**Agent**")
                st.markdown(turn.decision.user_message)
        st.download_button("导出审查记录", state.model_dump_json(indent=2),
                           file_name="review.json", mime="application/json")
        if st.button('生成 PLAN.md 草稿'):
            try:
                review_with_progress(state, '', plan=True)
                st.session_state.critic_state = state
                st.rerun()
            except Exception:
                st.error('草稿生成失败，请重试。原会话保留，未写入本地方案文件。')
        if state.plan_markdown and state.plan_source_turn == state.turn_count:
            with st.expander('预览交接方案', expanded=True):
                st.markdown(state.plan_markdown)
            filename = st.text_input('保存文件名', value='PLAN.md')
            draft_key = hashlib.sha256(state.plan_markdown.encode()).hexdigest()[:16]
            confirmed = st.checkbox('我已阅读草稿，确认保存为待实施、待验证的方案', key=f'plan_confirm_{draft_key}')
            if st.button('确认并保存方案', disabled=not confirmed):
                try:
                    path = save_plan(state, workspace_path(), filename)
                    st.success(f'已保存：{path}')
                except (OSError, ValueError) as exc:
                    st.error(str(exc))
        if not state.finished:
            if st.button("结束讨论并生成最终分析"):
                try:
                    decision = review_with_progress(state, "请基于全部讨论生成最终分析。", finalize=True)
                    st.session_state.last_message = decision.user_message
                    st.rerun()
                except Exception:
                    st.error("分析生成失败，请检查连接后重试。原记录已保留。")
            response = st.text_area("你的补充", height=140)
            if st.button("提交补充", type="primary"):
                try:
                    decision = review_with_progress(state, response)
                    st.session_state.critic_state = state
                    st.session_state.last_message = decision.user_message
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            st.success("本阶段审查已结束。可以生成交接方案，或继续修改。")
            if st.button('继续修改方案'):
                try:
                    critic.reopen(state)
                    st.session_state.critic_state = state
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        with st.expander("原始方案"):
            st.write(state.proposal)

    with right:
        if state.papers or state.searches:
            with st.expander('检索记录与参考文献'):
                for search in state.searches:
                    st.caption(f'{search.query} · {search.status} · {len(search.paper_ids)} 篇')
                for paper in state.papers:
                    st.markdown(f'[{paper.id}] [{paper.title}]({paper.url})')
                    st.caption(f'{paper.year or "年份未提供"} · {paper.provider} · 仅元数据/摘要')
        st.subheader("问题清单")
        if not state.problems:
            st.info("正在探索研究方向，尚未进入缺陷审查。" if state.workflow.value == 'explore' else "当前没有记录到重大问题。")
        for problem in state.problems:
            with st.container(border=True):
                st.markdown(f"**{problem.id} · {problem.type.value} · {problem.priority.value}**")
                st.write(problem.issue)
                st.caption(f"状态：{problem.status.value}｜{problem.status_reason}")
                st.write(f"影响：{problem.impact}")
                st.write(f"解决条件：{problem.resolution_criteria}")
