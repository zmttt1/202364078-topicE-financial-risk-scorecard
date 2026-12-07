# -*- coding: utf-8 -*-
"""
生成单文件 HTML 记分卡页面（离线可用，无外部依赖）
作者：赵明滔 学号：202364078 ｜ 数据来自 02_分析/中间结果/scorecard_app_data.json
"""
from pathlib import Path
import sys, json

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "02_分析" / "计算脚本或Notebook"))
import common as C

data = json.loads((C.MID / "scorecard_app_data.json").read_text(encoding="utf-8"))
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>上市公司财务风险预警与可解释记分卡 ｜ 赵明滔 202364078</title>
<style>
:root{--bg:#f4f6f9;--card:#fff;--ink:#1d2733;--muted:#6b7a8d;--line:#e3e9f0;
--blue:#2f6fb3;--orange:#e08a2e;--green:#3f9c6d;--red:#c0504d;--shadow:0 2px 14px rgba(28,50,80,.08)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font-family:"Microsoft YaHei","PingFang SC","Hiragino Sans GB",Arial,sans-serif;font-size:14px;line-height:1.65}
.wrap{max-width:1100px;margin:0 auto;padding:24px 20px 48px}
header{background:linear-gradient(120deg,#204a78,#2f6fb3);color:#fff;border-radius:14px;padding:24px 28px;box-shadow:var(--shadow)}
header h1{margin:0 0 6px;font-size:23px;letter-spacing:.5px}
header .sub{opacity:.9;font-size:13px}
header .tags{margin-top:12px;display:flex;gap:8px;flex-wrap:wrap}
header .tag{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);
border-radius:20px;padding:3px 12px;font-size:12px}
.notice{margin-top:14px;background:#fff8ec;border:1px solid #f0d9ae;color:#7a5a20;
border-radius:10px;padding:10px 14px;font-size:12.5px}
.panel{background:var(--card);border-radius:14px;box-shadow:var(--shadow);padding:20px 22px;margin-top:18px}
.panel h2{margin:0 0 14px;font-size:16px;border-left:4px solid var(--blue);padding-left:10px}
.controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
input,select{font:inherit;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink)}
input{width:220px}select{min-width:280px}
button{font:inherit;padding:9px 16px;border:0;border-radius:8px;background:var(--blue);color:#fff;cursor:pointer}
button:hover{background:#255a94}
.grid{display:grid;grid-template-columns:300px 1fr;gap:18px;margin-top:18px}
@media(max-width:820px){.grid{grid-template-columns:1fr}}
.scorebox{background:linear-gradient(160deg,#f7faff,#eef4fb);border:1px solid var(--line);
border-radius:12px;padding:22px;text-align:center}
.scorebox .lab{color:var(--muted);font-size:12px;letter-spacing:1px}
.scorebox .num{font-size:64px;font-weight:700;line-height:1.15;color:var(--blue)}
.scorebox .num.hi{color:var(--red)}
.scorebox .grade{display:inline-block;margin-top:6px;padding:5px 16px;border-radius:20px;
background:var(--blue);color:#fff;font-size:14px;font-weight:600}
.scorebox .grade.hi{background:var(--red)}
.scorebox .meta{margin-top:14px;font-size:12.5px;color:var(--muted);text-align:left;
border-top:1px dashed var(--line);padding-top:12px}
.scorebox .meta div{display:flex;justify-content:space-between;margin:3px 0}
.kv{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px dashed var(--line);font-size:13px}
.kv:last-child{border-bottom:0}
.kv span:first-child{color:var(--muted)}
.drivers{margin-top:4px}
.drv{padding:10px 0;border-bottom:1px solid var(--line)}
.drv:last-child{border-bottom:0}
.drv .top{display:flex;justify-content:space-between;align-items:baseline;gap:10px}
.drv .nm{font-weight:600}
.drv .pt{font-variant-numeric:tabular-nums;font-weight:700}
.pt.up{color:var(--red)}.pt.down{color:var(--green)}
.drv .dt{font-size:12px;color:var(--muted);margin-top:2px}
.bar{height:6px;background:#eef2f7;border-radius:4px;margin-top:7px;overflow:hidden}
.bar i{display:block;height:100%;border-radius:4px}
.trend{margin-top:6px}
.trend svg{width:100%;height:190px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--muted);font-weight:600;background:#f8fafc}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.foot{margin-top:18px;color:var(--muted);font-size:12px;text-align:center;line-height:1.9}
.pill{display:inline-block;padding:1px 8px;border-radius:12px;font-size:11.5px;background:#eef4fb;color:var(--blue)}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>上市公司财务风险预警与可解释记分卡</h1>
  <div class="sub">题目 E ｜ 《人工智能工具应用实践》期末大作业 ｜ 23级大数据（金融大数据分析方向）班</div>
  <div class="tags">
    <span class="tag">姓名：赵明滔</span><span class="tag">学号：202364078</span>
    <span class="tag" id="tagSeed">随机种子 20261015</span>
    <span class="tag" id="tagThr">决策阈值 0.17</span>
    <span class="tag" id="tagSample">100 家公司 × 3 年</span>
  </div>
</header>

<div class="notice">
  <b>使用边界：</b>本页为课程作业成果，数据为模拟脱敏数据。<b>仅用于课程分析，不构成投资建议</b>；
  风险分是排序与人工复核分派工具，<b>不是违约概率</b>，不输出任何买入/卖出建议。
  ≥50 分（代价最优阈值）即进入人工复核队列。
</div>

<div class="panel">
  <h2>查询公司</h2>
  <div class="controls">
    <input id="q" type="text" placeholder="输入公司编号 / 名称关键词" autocomplete="off">
    <select id="sel"></select>
    <select id="year"><option value="2025">2025 年</option><option value="2024">2024 年</option><option value="2023">2023 年</option></select>
    <button id="btn">查询</button>
    <span class="pill" id="cnt"></span>
  </div>
</div>

<div class="grid">
  <div class="panel">
    <h2>风险分与预警等级</h2>
    <div class="scorebox">
      <div class="lab">RISK SCORE / 0—100</div>
      <div class="num" id="score">--</div>
      <div class="grade" id="grade">请选择公司</div>
      <div class="meta">
        <div><span>公司</span><b id="mName">--</b></div>
        <div><span>编号</span><b id="mId">--</b></div>
        <div><span>行业</span><b id="mInd">--</b></div>
        <div><span>年度</span><b id="mYear">--</b></div>
        <div><span>模型概率</span><b id="mP">--</b></div>
        <div><span>实际标签</span><b id="mLabel">--</b></div>
        <div><span>建议动作</span><b id="mAction">--</b></div>
        <div><span>复核频率</span><b id="mFreq">--</b></div>
      </div>
    </div>
    <div style="margin-top:14px">
      <div class="kv"><span>基准分</span><b id="mBase">--</b></div>
      <div class="kv"><span>分值系数 k</span><b id="mK">--</b></div>
      <div class="kv"><span>有效 PDO</span><b id="mPdo">--</b></div>
      <div class="kv"><span>特征数</span><b id="mFeat">--</b></div>
    </div>
  </div>

  <div class="panel">
    <h2>Top3 主要驱动因素</h2>
    <div class="drivers" id="drivers"><div style="color:#6b7a8d">请选择公司后显示</div></div>
    <h2 style="margin-top:22px">三年风险分趋势</h2>
    <div class="trend" id="trend"></div>
  </div>
</div>

<div class="panel">
  <h2>当年 8 个原始财务数字（供现场口算复核）</h2>
  <table><thead><tr><th>项目</th><th>数值（元）</th><th>项目</th><th>数值（元）</th></tr></thead>
  <tbody id="raw8"></tbody></table>
  <div style="margin-top:10px;color:#6b7a8d;font-size:12px">
    金额单位：人民币元；比率字段由分析脚本按 02_分析/指标口径卡.csv 计算。原始数据未被修改。
  </div>
</div>

<div class="foot">
  数据与模型：训练期 2023—2024，最终成果含变更单新增 20 家公司（含新能源行业）。<br>
  阈值由「漏判:误判 = 5:1」业务代价推导；分数映射与等级规则见 02_分析/记分卡设计说明.md。<br>
  全部结果可由 <code>python 02_分析/计算脚本或Notebook/run_all.py</code> 一条命令复现。
</div>
</div>

<script>
const DATA = __APP_DATA__;
const META = DATA.meta;
const companies = DATA.companies;
const sel = document.getElementById('sel');
const q = document.getElementById('q');
const yearSel = document.getElementById('year');

document.getElementById('tagThr').textContent = '决策阈值 ' + META.阈值.toFixed(2);
document.getElementById('mK').textContent = META.分值系数k;
document.getElementById('mPdo').textContent = META.有效PDO + ' 分';
document.getElementById('mBase').textContent = META.基准分;
document.getElementById('mFeat').textContent = META.特征数 + ' 个';
document.getElementById('cnt').textContent = '共 ' + companies.length + ' 家公司 / ' +
  companies.reduce((s,c)=>s+c.years.length,0) + ' 条记录';

function fill(list){
  sel.innerHTML = list.map(c=>'<option value="'+c.company_id+'">'+c.company_id+' ｜ '+c.company_name+' ｜ '+c.industry+'</option>').join('');
}
fill(companies);
q.addEventListener('input', ()=>{
  const k = q.value.trim().toLowerCase();
  fill(companies.filter(c=>!k || c.company_id.toLowerCase().includes(k) || c.company_name.toLowerCase().includes(k)));
  if(sel.options.length) render();
});
sel.addEventListener('change', render);
yearSel.addEventListener('change', render);
document.getElementById('btn').addEventListener('click', render);

function fmt(v){ return v===null||v===undefined ? '—' : Number(v).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2}); }

function render(){
  const c = companies.find(x=>x.company_id===sel.value);
  if(!c) return;
  const yr = Number(yearSel.value);
  const r = c.years.find(y=>y.year===yr) || c.years[c.years.length-1];
  const hi = r.score >= 50;
  const scoreEl = document.getElementById('score');
  scoreEl.textContent = r.score.toFixed(1);
  scoreEl.className = 'num' + (hi?' hi':'');
  const g = document.getElementById('grade');
  g.textContent = r.grade; g.className = 'grade' + (hi?' hi':'');
  document.getElementById('mName').textContent = c.company_name;
  document.getElementById('mId').textContent = c.company_id;
  document.getElementById('mInd').textContent = c.industry;
  document.getElementById('mYear').textContent = r.year + ' 年';
  document.getElementById('mP').textContent = (r.p*100).toFixed(2) + '%';
  document.getElementById('mLabel').textContent = r.label===1 ? '1（次年风险警示）' : '0（无）';
  document.getElementById('mAction').textContent = r.action;
  document.getElementById('mFreq').textContent = r.freq;

  const maxAbs = Math.max(...r.drivers.map(d=>Math.abs(d.points)), 1);
  document.getElementById('drivers').innerHTML = r.drivers.map((d,i)=>{
    const up = d.points>0, w = Math.max(4, Math.abs(d.points)/maxAbs*100);
    return '<div class="drv"><div class="top"><span class="nm">'+ (i+1)+'. '+d.name +
      '<span class="pill" style="margin-left:8px">'+d.direction+'</span></span>'+
      '<span class="pt '+(up?'up':'down')+'">'+(d.points>0?'+':'')+d.points.toFixed(2)+' 分</span></div>'+
      '<div class="dt">分箱 '+d.bin+' ｜ 取值 '+d.value+' ｜ WOE '+d.woe+' ｜ 作用方向：'+d.direction+'</div>'+
      '<div class="bar"><i style="width:'+w+'%;background:'+(up?'#c0504d':'#3f9c6d')+'"></i></div></div>';
  }).join('');

  // 三年趋势 SVG
  const ys = c.years.slice().sort((a,b)=>a.year-b.year);
  const W=620,H=170,PL=56,PR=18,PT=20,PB=30;
  const xs = ys.map((_,i)=> PL + i*(W-PL-PR)/(Math.max(ys.length-1,1)));
  const yv = v => PT + (100-v)/100*(H-PT-PB);
  let grid='';
  [0,25,50,75,100].forEach(v=>{
    const y=yv(v);
    grid += '<line x1="'+PL+'" y1="'+y+'" x2="'+(W-PR)+'" y2="'+y+'" stroke="#e3e9f0" stroke-dasharray="3,3"/>'+
            '<text x="'+(PL-8)+'" y="'+(y+4)+'" text-anchor="end" font-size="11" fill="#6b7a8d">'+v+'</text>';
  });
  const thrY = yv(50);
  grid += '<line x1="'+PL+'" y1="'+thrY+'" x2="'+(W-PR)+'" y2="'+thrY+'" stroke="#e08a2e" stroke-width="1.5" stroke-dasharray="6,3"/>'+
          '<text x="'+(PL+4)+'" y="'+(thrY-6)+'" text-anchor="start" font-size="10" fill="#e08a2e">阈值 50 分</text>';
  const pts = ys.map((d,i)=>xs[i]+','+yv(d.score)).join(' ');
  let dots='';
  ys.forEach((d,i)=>{
    const ly = Math.max(PT+14, yv(d.score)-11);
    const anchor = i===0 ? 'start' : (i===ys.length-1 ? 'end' : 'middle');
    const lx = xs[i] + (i===0 ? 8 : (i===ys.length-1 ? -8 : 0));
    dots += '<circle cx="'+xs[i]+'" cy="'+yv(d.score)+'" r="5" fill="'+(d.score>=50?'#c0504d':'#2f6fb3')+'"/>'+
            '<text x="'+lx+'" y="'+ly+'" text-anchor="'+anchor+'" font-size="12" font-weight="600" fill="#1d2733">'+d.score.toFixed(1)+'</text>'+
            '<text x="'+xs[i]+'" y="'+(H-8)+'" text-anchor="middle" font-size="11" fill="#6b7a8d">'+d.year+'</text>';
  });
  document.getElementById('trend').innerHTML =
    '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet" role="img" aria-label="三年风险分趋势">'+
    grid+'<polyline points="'+pts+'" fill="none" stroke="#2f6fb3" stroke-width="2.5"/>'+dots+'</svg>';

  // 8 个原始数字
  const keys = Object.keys(r.raw8);
  let rows='';
  for(let i=0;i<keys.length;i+=2){
    const k1=keys[i], k2=keys[i+1];
    rows += '<tr><td>'+k1+'</td><td class="n">'+fmt(r.raw8[k1])+'</td>'+
            '<td>'+(k2||'')+'</td><td class="n">'+(k2?fmt(r.raw8[k2]):'')+'</td></tr>';
  }
  document.getElementById('raw8').innerHTML = rows;
}
render();
</script>
</body>
</html>
"""

out = HTML.replace("__APP_DATA__", payload)
(C.APP / "记分卡.html").write_text(out, encoding="utf-8")
print("[app] 生成 03_应用/记分卡.html，大小", len(out.encode("utf-8")), "字节，"
      f"内嵌 {len(data['companies'])} 家公司")
