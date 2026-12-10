"""Build local HTML release slides and a viewer of the actual proposal/PLAN files."""
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'examples/video/presentation'
PAGES = ['01-intro.html', '02-users.html', '02-value.html', '03-ethics.html',
         '04-features.html', '04-highlights.html', '05-proposal.html',
         '06-plan.html', '07-closing.html']
STYLE = '''
*{box-sizing:border-box}html,body{margin:0;width:1440px;min-height:1000px;background:#0b1020;color:#edf2fa;font-family:"Noto Sans CJK SC",sans-serif}
body{padding:58px 78px}header{display:flex;justify-content:space-between;color:#8394b3;font-size:16px;letter-spacing:1px}header a{color:inherit;text-decoration:none}
main{margin-top:64px}h1{font-size:76px;letter-spacing:-3px;line-height:1.12;margin:0 0 26px}h2{font-size:49px;line-height:1.3;margin:0 0 38px;font-weight:650}h3{font-size:27px;margin:0 0 14px}p{font-size:24px;line-height:1.75;margin:14px 0;color:#aebed4}.accent{color:#77dfcf}.eyebrow{color:#77dfcf;font-size:18px;letter-spacing:3px;margin-bottom:22px}.lead{font-size:35px;color:#edf2fa;line-height:1.6}.grid{display:grid;grid-template-columns:1fr 1fr;gap:36px}.thirds{display:grid;grid-template-columns:1fr 1fr 1fr;gap:26px}.card{padding:30px;border:1px solid #293951;border-radius:18px;background:#131d30}.card p{font-size:21px}.number{font-family:monospace;font-size:54px;color:#77dfcf}.rule{border-top:1px solid #293951;padding:25px 0;display:grid;grid-template-columns:240px 1fr;gap:32px}.rule p{font-size:22px;margin:0}.rule strong{font-size:25px}.tag{display:inline-block;border:1px solid #3e675e;color:#9ce4d7;border-radius:24px;padding:8px 19px;font-size:18px;margin:14px 8px 0 0}.flow{display:flex;align-items:center;gap:14px;margin:40px 0}.node{background:#18273b;border:1px solid #2b4257;border-radius:14px;padding:25px 20px;font-size:24px;flex:1;text-align:center}.arrow{color:#77dfcf;font-size:28px}.note{font-size:19px;color:#8192ae}.quote{border-left:3px solid #77dfcf;padding:15px 26px;margin-top:35px}.quote p{font-size:28px;color:#dce8f7}footer{position:fixed;left:78px;right:78px;bottom:35px;display:flex;justify-content:space-between;color:#6c809e;font-size:15px}.document{font-size:19px;line-height:1.75;white-space:pre-wrap;columns:2;column-gap:48px;color:#d5e0ef;max-height:730px;overflow:hidden;margin-top:28px}.document b{color:#77dfcf}.dochead{display:flex;justify-content:space-between;align-items:center}.path{font-family:monospace;color:#77dfcf;font-size:18px}.plan-grid{display:grid;grid-template-columns:340px 1fr;gap:36px;margin-top:24px}.plan-view{white-space:pre-wrap;font-size:19px;line-height:1.65;color:#d5e0ef;height:675px;overflow:auto;padding:28px;border:1px solid #2b4257;border-radius:16px;background:#131d30}.small{font-size:20px!important}
'''

STYLE += '''
.subtitle{position:fixed;left:78px;right:78px;bottom:65px;text-align:center;font-size:24px;line-height:1.6;color:#edf2fa;padding:12px 20px;border-top:1px solid #293951;background:#0b1020}
.document{max-height:620px}.plan-view{height:600px}
.agent-flow{display:block;width:100%;height:280px;margin:0 0 24px}
.feature-list{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}
.feature-list .card{padding:23px}.feature-list h3{font-size:24px}.feature-list p{font-size:19px;line-height:1.65;margin:0}
html,body{width:100%;height:100%;min-height:0;overflow:hidden}
body{padding:0}
.slide{position:absolute;top:0;left:50%;width:1440px;height:1000px;padding:58px 78px;transform:translateX(-50%) scale(var(--slide-scale,1));transform-origin:top center}
.slide footer,.slide .subtitle{position:absolute}
main{margin-top:52px}
.eyebrow{font-size:26px;letter-spacing:2px;margin-bottom:20px}
.intro h1,.closing h1{font-size:88px}
.intro .lead,.closing .lead{font-size:38px}
.intro-copy{margin-top:32px;font-size:27px;line-height:1.7}
.intro-loop{display:block;width:100%;height:320px;margin-top:28px}
.users .card{padding:36px;min-height:330px}
.users .card h3{font-size:30px;margin-top:12px}
.users .card p{font-size:24px;line-height:1.9}
.users .quote{margin-top:32px;padding:18px 28px;background:#131d30;border-radius:0 14px 14px 0}
.ethics .rule{padding:32px 0}
.features .agent-flow{height:310px;margin-bottom:32px}
.features .feature-list .card{padding:28px;min-height:200px}
.features .feature-list p{font-size:21px;line-height:1.75}
.proposal .document{padding:24px 30px;border:1px solid #293951;border-radius:16px;background:#131d30;max-height:600px;font-size:18px}
.proposal .note{font-size:24px}
.plan .plan-grid{grid-template-columns:310px 1fr;gap:32px;margin-top:34px}
.plan .plan-view{height:660px;margin:0;font-size:20px}
.handoff-list{display:grid;gap:20px;margin-top:26px}
.handoff-item{border-bottom:1px solid #293951;padding-bottom:20px}
.handoff-item strong{display:block;font-size:25px;font-weight:500}
.handoff-item p{font-size:20px;line-height:1.65;margin:8px 0 0}
.closing{padding-top:20px;text-align:center}
.closing h1{font-size:92px;margin-bottom:22px}
.closing .lead{font-size:40px}
.closing .thirds{margin-top:52px;gap:28px}
.closing .card{padding:32px;min-height:210px}
.closing .card h3{font-size:29px}
.closing .card p{font-size:24px;line-height:1.8}
.closing .handoff{margin:36px auto 0;padding:24px 0;border-top:1px solid #293951;display:flex;align-items:center;justify-content:center;gap:44px;font-size:27px;color:#aebed4}
.users .card{min-height:360px;padding:30px}
.users .card p{font-size:23px;line-height:1.7}
.users .card .consequence{border-top:1px solid #293951;padding-top:16px;font-size:21px;color:#77dfcf}
.users .quote p{font-size:25px}
.comparison,.ethics-table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:23px;line-height:1.65}
.comparison th,.ethics-table th{text-align:left;font-weight:500;color:#77dfcf;padding:16px 22px;background:#18273b}
.comparison td,.ethics-table td{padding:24px 22px;vertical-align:top;border-bottom:1px solid #293951;background:#111a2c;color:#c4d0e2;overflow-wrap:anywhere}
.comparison td:first-child,.ethics-table td:first-child{color:#edf2fa;font-weight:500}
.value-callout{display:flex;gap:26px;align-items:center;margin-top:32px;border-left:3px solid #77dfcf;padding:18px 26px;background:#131d30}
.value-callout strong{font-size:27px;white-space:nowrap}.value-callout p{font-size:24px;margin:0}
.ethics-table{font-size:21px;line-height:1.7}.ethics-table td{padding:20px}
.ethics .note{margin-top:20px;font-size:19px;line-height:1.7}
.case-strip{border:1px solid #293951;border-radius:16px;padding:24px;background:#131d30}
.case-label{font-size:21px;color:#77dfcf;margin-bottom:16px}
.case-steps{display:grid;grid-template-columns:1fr 36px 1fr 36px 1fr;gap:12px;align-items:start}
.case-step h3{font-size:27px}.case-step p{font-size:23px;line-height:1.75;margin:0}
.case-steps .arrow{padding-top:60px;text-align:center}
.case-benefit{margin:18px 0 0;padding-top:16px;border-top:1px solid #293951;font-size:23px;color:#edf2fa}
.highlights .grid{gap:26px;margin-top:26px}.highlights .card{padding:26px}
.highlights .card h3{font-size:26px}.highlights .card p{font-size:22px;line-height:1.7}
.highlights .note{font-size:18px;margin-top:16px}
'''

SUBTITLES = {
    '03-ethics.html': '把伦理要求落实为问题记录、人工确认和程序限制，并通过会话结果与边界测试检查。',
    '05-proposal.html': '接下来，以一份构造的共享设备预约方案为例，展示读取本地文件后的多轮讨论。',
}


def page(name, body, label='项目发布'):
    number = f'{PAGES.index(name) + 1:02} / {len(PAGES):02}'
    subtitle = (f'<div class="subtitle" aria-label="本页字幕">{escape(SUBTITLES[name])}</div>'
                if name in SUBTITLES else '')
    page_class = name.split('-', 1)[1].removesuffix('.html')
    html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ProposalCritic {label}</title><style>{STYLE}</style></head><body class="page-{page_class}"><div class="slide">
<header><a href="01-intro.html">ProposalCritic</a></header>
<main class="{page_class}">{body}</main>{subtitle}<footer><span></span><span>{number}</span></footer>
</div><script>
function fitSlide(){{document.documentElement.style.setProperty('--slide-scale',Math.min(document.documentElement.clientWidth/1440,document.documentElement.clientHeight/1000,1));}}
fitSlide();window.addEventListener('resize',fitSlide);
const pages={json.dumps(PAGES)};document.addEventListener('keydown',e=>{{let n=pages.indexOf(location.pathname.split('/').pop());if(e.key==='ArrowRight')location.href=pages[Math.min(n+1,pages.length-1)];if(e.key==='ArrowLeft')location.href=pages[Math.max(n-1,0)];}});</script></body></html>'''
    (OUT/name).write_text(html.replace('·', ' '), encoding='utf-8')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    page('01-intro.html','''<h1>ProposalCritic</h1><div class="lead">用于<span class="accent">负责任方案决策</span>的审议 Agent</div>
<p class="intro-copy">从一个研究方向或一份本地设计方案出发，<br>持续审查证据、逻辑、遗漏与风险，在讨论中逐步完善方案。</p>
<svg class="intro-loop" viewBox="0 0 1284 310" role="img" aria-label="提出方案，审查与追问，用户讨论与修订；修订后返回审查，用户确认后输出 PLAN.md">
<defs><marker id="loop-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10z" fill="#77dfcf"/></marker></defs>
<g fill="none" stroke="#77dfcf" stroke-width="2" marker-end="url(#loop-arrow)">
<path d="M220 102 H285"/><path d="M665 102 H735"/><path d="M995 102 H1065"/>
<path d="M865 146 V258 H475 V184"/>
</g>
<g fill="#18273b" stroke="#2b4257" stroke-width="1.5">
<rect x="0" y="58" width="220" height="88" rx="16"/><rect x="285" y="20" width="380" height="164" rx="16"/>
<rect x="735" y="58" width="260" height="88" rx="16"/><rect x="1065" y="58" width="218" height="88" rx="16"/>
</g>
<g fill="#edf2fa" text-anchor="middle" font-size="28">
<text x="110" y="112">提出方案</text><text x="475" y="61">审查与追问</text><text x="865" y="112">讨论与修订</text>
<text x="1174" y="95" font-size="22">确认后输出</text><text x="1174" y="127" fill="#77dfcf">PLAN.md</text>
<text x="475" y="103" font-size="22" fill="#aebed4">证据与假设 / 逻辑与一致性</text>
<text x="475" y="139" font-size="22" fill="#aebed4">遗漏场景 / 可行性 / 伦理影响</text>
<text x="670" y="241" font-size="23" fill="#77dfcf">根据补充和修改，再次审查</text>
</g></svg>''')
    page('02-users.html','''<div class="eyebrow">项目价值 / 目标用户与实际需求</div><h2>方案缺口，往往到实施时才暴露</h2><div class="thirds">
<div class="card"><div class="number">01</div><h3>项目团队</h3><p>功能写清了，却遗漏异常场景、受影响用户与验收条件。</p><p class="consequence">可能导致返工，或让用户承担错误设计的后果。</p></div>
<div class="card"><div class="number">02</div><h3>研究者与学生</h3><p>有研究方向，却难以区分合理假设、文献依据与未经验证的主张。</p><p class="consequence">可能在缺乏依据的方向上投入实验与时间。</p></div>
<div class="card"><div class="number">03</div><h3>开发者与维护者</h3><p>设计多次修改后，原有风险是否解决、还需验证什么并不清楚。</p><p class="consequence">交接时容易遗漏约束，重复讨论或带入旧问题。</p></div></div>
<div class="quote"><p>AI 可能产生幻觉，也可能过度肯定用户的设想。<br>在投入开发或实验前，需要把“看起来合理”进一步落实为有依据、可验证的选择。</p></div>''')
    page('02-value.html','''<div class="eyebrow">项目价值 / 现有不足与实际帮助</div><h2>把一次建议，推进为可追踪的决策</h2>
<table class="comparison"><colgroup><col style="width:21%"><col style="width:38%"><col style="width:41%"></colgroup>
<thead><tr><th>常见做法</th><th>容易留下的缺口</th><th>ProposalCritic 提供的帮助</th></tr></thead><tbody>
<tr><td>向 AI 一次性征求意见</td><td>回答流畅，但依据不足与过度肯定<br>可能不容易被识别。</td><td>围绕原文追问证据、逻辑与遗漏，<br>给出影响和可观察的解决条件。</td></tr>
<tr><td>照着固定清单自查</td><td>能覆盖常见问题，但未必能发现<br>具体修订引出的新冲突。</td><td>根据用户的最新修改再次审查，<br>保留问题 ID、状态与变化理由。</td></tr>
<tr><td>手工翻聊天记录交接</td><td>设计选择、待办和未验证主张<br>混在一起，需要重新整理。</td><td>确认后导出 PLAN.md，将设计、<br>实施任务、验收条件一起交接。</td></tr></tbody></table>
<div class="value-callout"><strong>本例的实际帮助</strong><p>从“先查后写”的预约方案，推进到明确并发约束、<br>维护确认范围与验收任务的实施方案。</p></div>''')
    page('03-ethics.html','''<div class="eyebrow">伦理设计 / 已落实的措施与验证</div><h2>迎合、过度自信与责任模糊</h2>
<table class="ethics-table"><colgroup><col style="width:21%"><col style="width:39%"><col style="width:40%"></colgroup>
<thead><tr><th>伦理风险</th><th>已落实的应对措施</th><th>已观察到的结果</th></tr></thead><tbody>
<tr><td>迎合与无依据判断</td><td>质疑需说明原文、影响和解决条件；<br>记录状态，不以挑错数量为目标。</td><td>第 2 轮确认并发设计后，P1 仍为<br>“待验证”，没有被当作测试通过。</td></tr>
<tr><td>越过用户做决定</td><td>用户确认取舍；/plan 只生成草稿，<br>/save 才落盘。拒绝覆盖与过期草稿。</td><td>演示中由用户确认后保存 PLAN.md；<br>测试中未确认的网页保存被禁用，<br>已有文件与过期草稿被拒绝保存。</td></tr>
<tr><td>隐私与文件越界</td><td>读取限定工作目录；拦截隐藏文件、<br>常见凭据文件和指向目录外的链接。</td><td>边界测试中，目录外路径、外链、<br>.env 与 config.json 均被拒绝读取。</td></tr></tbody></table>
<p class="note">数据去向：读取的正文会发给配置的模型，界面明确提示；文件拦截不等于正文自动脱敏。<br>以上为现有案例与程序边界测试结果，尚未量化验证幻觉或迎合的降低幅度。</p>''')
    page('04-features.html','''<div class="eyebrow">功能与工作流程</div><h2>已实现的核心功能</h2>
<svg class="agent-flow" viewBox="0 0 1284 280" role="img" aria-label="输入想法或本地方案，判断清晰度；模糊方向检索文献，具体方案审查证据、逻辑、遗漏与风险；提出问题后由用户补充，循环更新方案，确认后生成并保存 PLAN.md">
<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#77dfcf"/></marker></defs>
<g fill="none" stroke="#77dfcf" stroke-width="2" marker-end="url(#arrow)">
<path d="M170 120 H210"/><path d="M370 120 H395 V54 H430"/><path d="M395 120 V186 H430"/>
<path d="M650 54 H681 V120 H715"/><path d="M650 186 H681 V120"/>
<path d="M900 120 H945"/><path d="M1105 120 H1140"/>
<path d="M1025 158 V258 H290 V158"/>
</g>
<g fill="#18273b" stroke="#2b4257" stroke-width="1.5">
<rect x="0" y="82" width="170" height="76" rx="13"/><rect x="210" y="82" width="160" height="76" rx="13"/>
<rect x="430" y="16" width="220" height="76" rx="13"/><rect x="430" y="148" width="220" height="76" rx="13"/>
<rect x="715" y="82" width="185" height="76" rx="13"/><rect x="945" y="82" width="160" height="76" rx="13"/>
<rect x="1140" y="82" width="143" height="76" rx="13"/>
</g>
<g fill="#edf2fa" text-anchor="middle" font-size="22">
<text x="85" y="113">输入想法</text><text x="85" y="143">或本地方案</text><text x="290" y="128">判断清晰度</text>
<text x="540" y="47">模糊方向</text><text x="540" y="77" fill="#77dfcf">检索文献与探索</text>
<text x="540" y="179">具体方案</text><text x="540" y="209" font-size="20" fill="#77dfcf">证据 / 逻辑 / 遗漏 / 风险</text>
<text x="807" y="113">提出关键问题</text><text x="807" y="143">更新问题状态</text>
<text x="1025" y="113">用户补充</text><text x="1025" y="143">或确认方案</text>
<text x="1211" y="113">生成并保存</text><text x="1211" y="143" fill="#77dfcf">PLAN.md</text>
<text x="658" y="248" font-size="18" fill="#aebed4">补充与修订后继续讨论</text>
</g></svg>
<div class="feature-list">
<div class="card"><h3>本地方案读取</h3><p>直接读取工作目录中的文件，围绕原文讨论。</p></div>
<div class="card"><h3>文献辅助探索</h3><p>检索相关文献，形成候选问题与验证思路。</p></div>
<div class="card"><h3>持续多轮讨论</h3><p>保留问题状态，终端与 /web 接续同一会话。</p></div>
<div class="card"><h3>方案确认与交接</h3><p>/plan 生成草稿，用户通过 /save 确认保存。</p></div></div>''')
    page('04-highlights.html','''<div class="eyebrow">项目亮点 / 用同一示例观察改进过程</div><h2>修订之后，继续追问新出现的风险</h2>
<div class="case-strip"><div class="case-label">共享设备预约方案的实际讨论记录</div><div class="case-steps">
<div class="case-step"><h3>发现并发漏洞</h3><p>第 1 轮：指出“先查后写”<br>不能保证预约不冲突，<br>请用户选择约束机制。</p></div>
<span class="arrow">→</span><div class="case-step"><h3>追踪修订影响</h3><p>第 2、3 轮：继续发现<br>维护跨表冲突，以及<br>确认列表可能已经过期。</p></div>
<span class="arrow">→</span><div class="case-step"><h3>明确设计与验收</h3><p>最终确认：列表变化时<br>重新确认，不扩大取消范围；<br>把并发验证任务写入方案。</p></div></div>
<p class="case-benefit">对用户的帮助：既补足技术条件，也明确学生预约何时会受影响、由谁确认。</p></div>
<div class="grid"><div class="card"><h3>跨轮次、跨界面保留问题</h3><p>演示中从终端切换到 /web 后继续讨论，<br>返回终端仍保留更新记录，无需重述背景。</p></div>
<div class="card"><h3>将讨论转成可交接的结果</h3><p>五轮后实际保存 PLAN.md，保留 P1–P7<br>及其验收条件，让执行者知道还要验证什么。</p></div></div>
<p class="note">示例输入为构造场景，回复来自实际 API 调用；展示的是设计改进与交接结果，预约系统尚未实现或验收。</p>''')
    proposal=(ROOT/'examples/video/workspace/proposal.md').read_text()
    page('05-proposal.html',f'''<div class="dochead"><h2 style="font-size:43px;margin:0">示例：共享设备预约</h2><span class="path">proposal.md</span></div><p class="note">用户输入原始方案设计，与 Agent 进行讨论</p><div class="document">{escape(proposal)}</div>''','典型场景 构造方案')
    plan_file=ROOT/'examples/video/workspace/PLAN.md'
    if plan_file.exists():
        plan=plan_file.read_text()
        page('06-plan.html',f'''<div class="dochead"><h2 style="font-size:43px;margin:0">已保存的实施方案</h2><span class="path">PLAN.md</span></div>
<div class="plan-grid"><div><div class="tag">用户确认保存</div><div class="handoff-list">
<div class="handoff-item"><strong>已确认的设计</strong><p>讨论后的选择与约束</p></div>
<div class="handoff-item"><strong>实施与验收</strong><p>具体任务和完成条件</p></div>
<div class="handoff-item"><strong>影响与未决问题</strong><p>责任分工和证据缺口</p></div>
</div><div class="quote"><p style="font-size:25px">交给开发 Agent，<br>或交由用户审核。</p></div></div><pre class="plan-view">{escape(plan)}</pre></div>''','交接产物')
    page('07-closing.html','''<div class="eyebrow">项目发布总结</div><h1>ProposalCritic</h1><div class="lead">用于<span class="accent">负责任方案决策</span>的审议 Agent</div>
<div class="thirds">
<div class="card"><h3>审查方案</h3><p>核对证据与逻辑，<br>发现遗漏场景与风险。</p></div>
<div class="card"><h3>共同完善</h3><p>在多轮讨论中修订，<br>由用户确认关键取舍。</p></div>
<div class="card"><h3>交接执行</h3><p>保存设计与验收任务，<br>保留需要验证的问题。</p></div>
</div><div class="handoff"><span>研究方向 / 本地方案</span><span class="accent">→ 多轮审议 →</span><span>PLAN.md</span></div>''','项目发布总结')


if __name__=='__main__':
    main()
