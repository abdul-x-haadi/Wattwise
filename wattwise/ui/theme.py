"""Colour tokens and the small amount of CSS that Streamlit's own theme cannot express."""
import streamlit as st

BG, SURFACE, LINE = "#101D2B", "#172839", "#2A4055"
TEXT, MUTED = "#F3F7FA", "#A9BBCB"
LIME, BLUE, AMBER, RED = "#A3E635", "#38BDF8", "#F59E0B", "#FB7185"
LIME_MARK = "#7FB02A"   # calmer lime for large chart areas

CSS = f"""
<style>
.block-container {{ padding-top: 5rem; padding-bottom: 4rem; max-width: 1180px; }}
h1 {{ font-size: clamp(1.7rem, 1.2rem + 1.8vw, 2.4rem) !important; font-weight: 700 !important; letter-spacing: -.02em; text-wrap: balance; }}
h2 {{ font-size: 1.3rem !important; font-weight: 650 !important; letter-spacing: -.01em; }}
h3 {{ font-size: 1.05rem !important; font-weight: 650 !important; }}
button[kind^="primary"]:not(:disabled), button[kind^="primary"]:not(:disabled) * {{ color: {BG} !important; font-weight: 650; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {MUTED} !important; opacity: 1 !important; }}
.ww-sub {{ color: {MUTED}; max-width: 72ch; margin: -.6rem 0 .6rem; line-height: 1.5; }}
.ww-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; }}
.ww-stat {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: .75rem; padding: .95rem 1.05rem; min-width: 0; transition: border-color .2s; }}
.ww-stat:hover {{ border-color: #42607C; }}
.ww-stat.main {{ background: {LIME}; border-color: {LIME}; }}
.ww-stat.main * {{ color: {BG} !important; }}
.ww-stat .k {{ color: {MUTED}; font-size: .86rem; }}
.ww-stat .v {{ font-size: 1.75rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.25; font-variant-numeric: tabular-nums; }}
.ww-stat .d {{ color: {MUTED}; font-size: .84rem; line-height: 1.4; }}
.ww-stat.warn .v {{ color: {AMBER}; }} .ww-stat.bad .v {{ color: {RED}; }} .ww-stat.good .v {{ color: {LIME}; }}
.ww-panel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: .75rem; padding: 1.1rem 1.2rem; }}
.ww-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: .2rem 1rem; }}
.ww-now {{ font-size: 1.15rem; font-weight: 650; }}
.ww-dim {{ color: {MUTED}; font-size: .88rem; line-height: 1.45; }}
.ww-ribbon {{ position: relative; height: 46px; border-radius: .45rem; overflow: hidden; background: #35521F; margin-top: .9rem; }}
.ww-ribbon .off {{ position: absolute; top: 0; bottom: 0; background: repeating-linear-gradient(135deg, {AMBER} 0 7px, #C97F06 7px 14px); border-inline: 2px solid {SURFACE}; }}
.ww-ribbon .now, .ww-lane .now {{ position: absolute; top: 0; bottom: 0; width: 3px; margin-left: -1px; background: #fff; }}
.ww-lane {{ position: relative; height: 12px; border-radius: 6px; background: #0F2030; margin: .25rem 0 .1rem; overflow: hidden; }}
.ww-lane .job {{ position: absolute; top: 0; bottom: 0; background: {BLUE}; border-radius: 6px; min-width: 6px; }}
.ww-ticks {{ display: flex; justify-content: space-between; color: {MUTED}; font-size: .76rem; margin: .35rem 0 .2rem; font-variant-numeric: tabular-nums; }}
.ww-key {{ display: flex; flex-wrap: wrap; gap: .3rem 1.1rem; font-size: .82rem; color: {MUTED}; margin-top: .5rem; }}
.ww-key i {{ display: inline-block; width: .8rem; height: .8rem; border-radius: .2rem; margin-right: .4rem; vertical-align: -1px; }}
.ww-meter {{ position: relative; height: 26px; border-radius: 13px; background: #0F2030; border: 1px solid {LINE}; overflow: hidden; margin: .8rem 0 .35rem; }}
.ww-meter .fill {{ position: absolute; inset: 0 auto 0 0; border-radius: 13px; transition: width .5s ease; }}
.ww-meter .proj {{ position: absolute; top: 0; bottom: 0; border-right: 3px dashed #fff; }}
.ww-tag {{ display: inline-block; font-size: .78rem; font-weight: 600; padding: .12rem .55rem; border-radius: .35rem; border: 1px solid currentColor; white-space: nowrap; }}
.ww-src {{ color: {MUTED}; font-size: .82rem; line-height: 1.5; }} .ww-src a {{ color: {BLUE}; }}
table.ww {{ width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }}
table.ww td, table.ww th {{ padding: .5rem .3rem; border: 0; border-bottom: 1px solid {LINE}; text-align: left; vertical-align: top; }}
table.ww th {{ color: {MUTED}; font-weight: 500; font-size: .84rem; }}
table.ww .n {{ text-align: right; white-space: nowrap; }}
table.ww tr.sum td {{ font-weight: 700; border-bottom: 0; font-size: 1.05rem; }}
table.ww small {{ color: {MUTED}; display: block; }}
@media (max-width: 640px) {{ .ww-stats {{ grid-template-columns: 1fr 1fr; gap: .6rem; }} .ww-stat {{ padding: .75rem .8rem; }} .ww-stat .v {{ font-size: 1.4rem; }} .ww-panel {{ padding: .9rem; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
</style>
"""


def inject():
    st.html(CSS)
