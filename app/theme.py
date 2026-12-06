"""Look of the app, from the chat-view design in docs/chatview.html ("PIT WALL", dark, F1 red + telemetry colours).

Streamlit widgets are styled through the CSS classes Streamlit adds for keyed containers (`st-key-<key>`).
"""
from __future__ import annotations

import html

import streamlit as st

COLORS = {
    "primary": "#E10600", "base": "#15151E", "header": "#0B0B10", "panel": "#1E1E28", "card": "#262630",
    "outline": "#2F2F3A", "text2": "#A9A9B5", "muted": "#6C6C78", "green": "#3DDC84", "amber": "#FFB800",
    "cyan": "#27F4D2", "purple": "#A970FF", "blue": "#3671C6", "orange": "#FF8000", "sky": "#64C4FF",
}
# node colours of the subgraph drawing, by label
NODE_COLORS = {"Result": COLORS["purple"], "Driver": COLORS["sky"], "Race": COLORS["amber"],
               "Circuit": COLORS["green"], "Constructor": COLORS["orange"], "Season": COLORS["cyan"]}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=JetBrains+Mono:wght@400;600&family=Titillium+Web:ital,wght@0,400;0,600;0,700;1,700&display=swap');
:root{--pw-red:#E10600;--pw-base:#15151E;--pw-header:#0B0B10;--pw-panel:#1E1E28;--pw-card:#262630;--pw-outline:#2F2F3A;
--pw-text2:#A9A9B5;--pw-muted:#6C6C78;--pw-green:#3DDC84;--pw-amber:#FFB800;--pw-cyan:#27F4D2;--pw-purple:#A970FF;
--pw-mono:'JetBrains Mono',ui-monospace,monospace;--pw-label:'Barlow Condensed',sans-serif;}
html,body,.stApp,.stMarkdown,button,input,textarea{font-family:'Titillium Web',sans-serif;}
.stApp{background:var(--pw-base);}
header[data-testid="stHeader"]{background:transparent;height:0;}
.block-container{max-width:1440px;padding-top:0.6rem;padding-bottom:1rem;}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none;}

/* header */
.pw-brand{display:flex;align-items:center;gap:8px;height:40px}
.pw-brand .mark{display:inline-block;width:10px;height:16px;background:var(--pw-red);transform:skewX(-12deg);border-radius:2px}
.pw-brand .word{font-weight:700;font-style:italic;letter-spacing:.4px;font-size:16px;color:#fff}
.pw-brand .sub{font-family:var(--pw-mono);font-size:12px;color:var(--pw-text2);margin-left:8px}
.st-key-navbar{background-color:#0B0B10;background-image:repeating-linear-gradient(60deg,#0B0B10 0px,#0B0B10 18px,#15151E 18px,#15151E 28px);
  border:1px solid var(--pw-outline);border-radius:8px;padding:6px 16px;}
.st-key-nav_chat button,.st-key-nav_pred button{background:transparent!important;border:none!important;border-radius:0!important;
  border-bottom:3px solid transparent!important;font-size:20px!important;font-weight:700;color:var(--pw-text2)!important;padding:10px 4px!important;}
.st-key-nav_chat button p,.st-key-nav_pred button p{font-size:20px!important;font-weight:700}
.pw-nav-active button{color:#fff!important;border-bottom:3px solid var(--pw-red)!important;}
.pw-pill{display:inline-flex;align-items:center;gap:8px;border-radius:999px;background:var(--pw-header);border:1px solid var(--pw-outline);
  padding:4px 12px;font-family:var(--pw-mono);font-size:12px;color:#fff;white-space:nowrap;float:right;margin-top:10px}
.pw-dot{width:8px;height:8px;border-radius:50%;display:inline-block}

/* session context strip */
.pw-strip{background:var(--pw-header);border:1px solid var(--pw-outline);border-radius:8px;padding:10px 16px;display:flex;
  flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px}
.pw-strip .left{display:flex;flex-wrap:wrap;align-items:center;gap:16px}
.pw-ctx{border-radius:999px;background:var(--pw-panel);border:1px solid var(--pw-outline);padding:6px 16px;display:flex;flex-direction:column;line-height:1.2}
.pw-ctx b{font-family:var(--pw-label);font-size:12px;letter-spacing:.48px;text-transform:uppercase;color:#fff}
.pw-ctx span{font-family:var(--pw-mono);font-size:12px;color:var(--pw-text2)}
.pw-slot{display:flex;flex-direction:column;align-items:center;gap:4px;min-width:56px}
.pw-slot .ring{width:40px;height:40px;border-radius:50%;background:var(--pw-card);border:1px solid var(--pw-outline);display:flex;
  align-items:center;justify-content:center;font-family:var(--pw-mono);font-size:11px;color:#fff}
.pw-slot.empty .ring{background:var(--pw-header);border-style:dashed;color:var(--pw-text2)}
.pw-slot .cap{font-family:var(--pw-label);font-size:12px;letter-spacing:.48px;text-transform:uppercase;color:#fff;max-width:170px;
  text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pw-slot.empty .cap{color:var(--pw-text2)}
.pw-chip{display:inline-flex;align-items:center;border-radius:999px;background:var(--pw-panel);border:1px solid var(--pw-outline);
  padding:4px 12px;font-family:var(--pw-mono);font-size:12px;color:var(--pw-cyan)}
.pw-chip.amber{color:var(--pw-amber)} .pw-chip.muted{color:var(--pw-text2)}

/* quick prompt chips */
.st-key-chips [data-testid="stButtonGroup"] button{border-radius:999px;background:var(--pw-card);border:1px solid var(--pw-outline);font-weight:700}

/* conversation panel */
.st-key-convo{background:var(--pw-panel);border:1px solid var(--pw-outline);border-radius:8px;padding:16px;}
.pw-user{display:flex;justify-content:flex-end;margin:4px 0}
.pw-user div{background:var(--pw-red);color:#fff;border-radius:22px;padding:8px 16px;max-width:85%;font-weight:600;font-size:14px}
[class*="st-key-card-"]{background:var(--pw-card);border:1px solid var(--pw-outline);border-radius:8px;padding:14px 16px;gap:6px}
[class*="st-key-card-"] p,[class*="st-key-card-"] li{font-size:14px;line-height:21px;color:#E8E8EE}
[class*="st-key-errcard-"]{background:var(--pw-panel);border:1px solid var(--pw-red);border-radius:8px;padding:14px 16px;gap:6px}
[class*="st-key-errcard-"] p,[class*="st-key-errcard-"] li{font-size:13px;color:var(--pw-text2)}
[class*="st-key-clarify-"]{background:var(--pw-base);border:1px solid var(--pw-outline);border-left:4px solid var(--pw-amber);
  border-radius:8px;padding:14px 16px;max-width:640px}
[class*="st-key-state-"]{background:var(--pw-card);border:1px solid var(--pw-outline);border-radius:8px;padding:12px 16px;max-width:720px}
[class*="st-key-clarify-"] button{border-radius:999px}
.pw-cardhead{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--pw-outline);padding-bottom:8px;
  font-family:var(--pw-mono);font-size:12px;color:var(--pw-text2);gap:8px}
.pw-cardhead{gap:4px 12px}.pw-cardhead>span:last-child{white-space:nowrap}.pw-cardhead>span:first-child{min-width:0;overflow-wrap:anywhere}
.pw-cardhead .tag{color:var(--pw-cyan)} .pw-cardhead .err{color:#fff;font-weight:600}
.pw-statehead{display:flex;justify-content:space-between;font-family:var(--pw-label);font-size:12px;letter-spacing:.48px;
  text-transform:uppercase;color:var(--pw-text2)}
.pw-statehead .mono{font-family:var(--pw-mono);text-transform:none;letter-spacing:0}
.pw-amber{color:var(--pw-amber)!important} .pw-red{color:var(--pw-red)!important} .pw-green{color:var(--pw-green)!important}
.pw-cyan{color:var(--pw-cyan)!important}
[data-testid="stChatInput"]{border-radius:999px!important;background:var(--pw-header)!important;border:1px solid var(--pw-outline)!important}
[data-testid="stChatInput"] textarea{font-size:14px}
[data-testid="stChatInputSubmitButton"]{background:var(--pw-red)!important;border-radius:999px!important;color:#fff!important}

/* retrieval trace panel */
.st-key-trace{background:var(--pw-panel);border:1px solid var(--pw-outline);border-radius:8px;padding:0 16px 16px 16px;
  background-image:repeating-linear-gradient(to bottom,rgba(255,255,255,.018) 0px,rgba(255,255,255,.018) 1px,transparent 1px,transparent 4px)}
.pw-term{display:flex;justify-content:space-between;align-items:center;background:var(--pw-header);border-bottom:1px solid var(--pw-outline);
  margin:0 -16px;padding:8px 16px;border-radius:8px 8px 0 0}
.pw-term .lights span{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:4px}
.pw-term .title{font-family:var(--pw-label);font-size:12px;letter-spacing:.48px;text-transform:uppercase;color:#fff;margin-left:6px}
.pw-term .uri{font-family:var(--pw-mono);font-size:12px;color:var(--pw-cyan)}
.pw-cursor{display:inline-block;width:6px;height:14px;background:var(--pw-cyan);margin-left:4px;vertical-align:middle;animation:pwblink 1s steps(2,start) infinite}
@keyframes pwblink{0%,49%{opacity:1}50%,100%{opacity:0}}
.pw-label{font-family:var(--pw-label);font-size:12px;letter-spacing:.48px;text-transform:uppercase;color:var(--pw-text2);margin:14px 0 6px}
.pw-kv{background:var(--pw-header);border:1px solid var(--pw-outline);border-radius:8px;padding:10px 12px;display:grid;
  grid-template-columns:1fr 1fr;gap:4px 24px;font-family:var(--pw-mono);font-size:12px}
.pw-kv div{display:flex;justify-content:space-between;gap:8px;min-width:0}
.pw-kv div span:first-child{color:var(--pw-text2)} .pw-kv div span:last-child{color:#fff;text-align:right;overflow-wrap:anywhere}
.pw-kv .wide{grid-column:span 2;border-bottom:1px solid var(--pw-outline);padding-bottom:4px}
.pw-rel{background:var(--pw-header);border:1px solid var(--pw-outline);border-radius:0 0 8px 8px;padding:8px 12px;
  font-family:var(--pw-mono);font-size:12px;color:var(--pw-text2);display:flex;flex-direction:column;gap:4px}
.pw-empty-trace{font-family:var(--pw-mono);font-size:12px;color:var(--pw-text2);padding:24px 0}
[data-testid="stCode"] pre{background:var(--pw-header)!important;border:1px solid var(--pw-outline);font-size:12px}
.st-key-trace [data-testid="stExpander"]{background:var(--pw-header);border-color:var(--pw-outline)}

/* chat view fills the window: the page never scrolls, the conversation and the trace scroll on their own.
   Heights flow down by flexbox, so a header that wraps onto two lines just leaves the panels a bit less room.
   Narrow (stacked columns) or very short windows keep normal page scrolling. */
@media (min-width:641px) and (min-height:520px){
  [data-testid="stMainBlockContainer"]:has(.st-key-convo){height:100vh;height:100dvh;overflow:hidden;display:flex;
    flex-direction:column;padding-top:.4rem;padding-bottom:.6rem}
  [data-testid="stMainBlockContainer"]:has(.st-key-convo)>[data-testid="stVerticalBlock"]{flex:1 1 0;min-height:0;
    flex-wrap:nowrap;gap:.5rem}
  [data-testid="stMainBlockContainer"]>[data-testid="stVerticalBlock"]>[data-testid="stLayoutWrapper"]:has(.st-key-convo){
    flex:1 1 0!important;min-height:0;height:auto!important}
  [data-testid="stHorizontalBlock"]:has(.st-key-convo){height:100%;align-items:stretch;flex-wrap:nowrap}
  [data-testid="stHorizontalBlock"]:has(.st-key-convo)>[data-testid="stColumn"],
  [data-testid="stHorizontalBlock"]:has(.st-key-convo)>[data-testid="stColumn"]>[data-testid="stVerticalBlock"]{
    height:100%!important;min-height:0;flex-wrap:nowrap}
  [data-testid="stLayoutWrapper"]:has(>.st-key-convo),[data-testid="stLayoutWrapper"]:has(>.st-key-trace),
  [data-testid="stLayoutWrapper"]:has(>.st-key-thread){flex:1 1 0!important;min-height:0;height:auto!important}
  .st-key-convo,.st-key-trace,.st-key-thread{height:100%!important;max-height:100%!important;min-height:0}
  .st-key-convo{flex-wrap:nowrap;padding:12px}
  .st-key-thread,.st-key-trace{overflow-y:auto!important;overflow-x:hidden;flex-wrap:nowrap!important}
  .st-key-thread>*,.st-key-trace>*{flex-shrink:0}
}
/* compact header, so the panels get the height */
.st-key-navbar{padding:0 16px}
.st-key-nav_chat button,.st-key-nav_pred button{padding:6px 4px!important}
.pw-pill{margin-top:4px}
.pw-strip{padding:6px 12px}
.pw-slot{gap:2px}
.pw-slot .ring{width:28px;height:28px}
"""


def inject() -> None:
    st.html(f"<style>{CSS}</style>")


def esc(text) -> str:
    return html.escape(str(text))


def md_safe(text: str) -> str:
    """Model text for st.markdown: '$' would start LaTeX."""
    return str(text).replace("$", r"\$")
