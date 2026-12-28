"""NIFTY Flow | Streamlit entry point.

Run locally with: python -m streamlit run NiftyChain.py
Based on https://github.com/Talkative-Banana/NSE-Option-Chain (MIT).
The original's visual rules are available in Classic. Data adapters, replay,
analytics, report export and the default interface are new in this edition.

MIT License

Copyright (c) 2026 Lakshay Bansal

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import os
import re
import zlib
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from datetime import time as clock
from html import escape
from pathlib import Path

import streamlit as st

DASHBOARD_TEMPLATE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>NIFTY Flow · NSE snapshots</title>
<style>
:root{--ink:#132f43;--mute:#51697d;--line:#d9e4e9;--ce:#008750;--pe:#ce283e;--ceBar:#10ac72;--peBar:#ed4859;--navy:#12374c;--blue:#3667cd}
*{box-sizing:border-box}
body{margin:0;background:#f2f6f8;color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1250px;margin:24px auto;padding:0 24px 26px}
body.embed{background:white}
.embed main{padding:0;margin:0;max-width:100%}.embed #standalone{display:none}
.top,.cluster,.spread,.settings,.headline,.chartMeta,.nav,.total,.details,.foot{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.top,.spread,.settings,.chartMeta,.nav,.foot{justify-content:space-between}
.top{margin-bottom:18px}.top h1{margin:0;font-size:24px;letter-spacing:-.8px}
.logo{display:flex;gap:3px;justify-content:center;align-items:center;height:36px;width:36px;background:var(--navy);border-radius:10px}
.logo i{width:4px;background:#65ebc5;transform:skew(-12deg);height:12px;border-radius:1px}
.logo i:nth-child(2){height:21px;background:white}.logo i:nth-child(3){height:16px}
.tag{font-size:10px;font-weight:750;text-transform:uppercase;letter-spacing:.85px;border-radius:5px;padding:6px 9px;color:#805012;background:#ffedc9}
button,.btn,select{font:inherit;font-weight:600;font-size:13px;border-radius:7px;background:white;border:1px solid #ccdae2;padding:7px 12px;color:var(--ink);cursor:pointer;white-space:nowrap}
button:hover,.btn:hover,select:hover{border-color:var(--navy);background:#f3f8fb}
button:focus-visible,select:focus-visible,input:focus-visible,.btn:focus-within{outline:2px solid #537fe2;outline-offset:2px}
button[disabled]{opacity:.38;cursor:default}
.group{display:flex;gap:3px;background:#eef3f6;border-radius:9px;padding:3px;max-width:100%;overflow:auto;scrollbar-width:thin}
.group button{font-size:12px;line-height:1.35;background:transparent;border:1px solid transparent;color:var(--mute);padding:7px 10px;flex:1}
.group button[aria-pressed=true]{background:var(--navy);color:white;box-shadow:0 1px 3px #122e4022}
.group button:not(:disabled):hover{box-shadow:inset 0 0 0 1px #9eb7c9}
.card{border:1px solid var(--line);border-radius:14px;background:white;overflow:hidden}
.pad{padding:18px 20px}
.settings{gap:8px}.eyebrow,small{font-size:11px;font-weight:700;letter-spacing:.82px;text-transform:uppercase;color:var(--mute)}
.meta,.hint,.note,.foot{font-size:12px;color:var(--mute)}
.ce{color:var(--ce)}.pe{color:var(--pe)}.dot{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px;background:currentColor}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:18px 0 0;border-block:1px solid var(--line);padding:14px 0;gap:0}
.metric{padding:0 18px;border-left:1px solid var(--line)}
.metric:first-child{padding-left:0;border:0}
.metric strong{font-weight:700;display:block;letter-spacing:-.7px;font-size:clamp(19px,2vw,26px);line-height:1.25;margin:4px 0;overflow-wrap:anywhere}
.metric em{font-size:12px;color:var(--mute);font-style:normal}
h2{font-size:16px;letter-spacing:-.3px;margin:0}
.chartMeta{margin:15px 0 6px}.chartMeta span{font-size:12px;font-weight:600}
#bars{width:100%;display:block;cursor:crosshair;touch-action:pan-y}
#bars text{font-family:"Segoe UI",Arial,sans-serif;fill:#5d7182;font-size:11px}
#bars text.focus{font-weight:700;fill:#12374c}
#bars .track{pointer-events:none}
.nav{margin-top:5px;gap:10px}.nav input{flex:1;min-width:48px;accent-color:var(--navy);cursor:ew-resize;margin:0}
.nav button{padding:4px 9px;font-size:12px}
.timebox{font-size:12px;font-weight:700;background:#eef4f7;padding:5px 10px;border-radius:5px;min-width:100px;text-align:center}
#coverage{margin-top:10px}
#tableBox{margin-top:16px}
.details{gap:5px}.details b{font-size:16px}.details span{font-weight:600;color:var(--mute)}
.sheet{overflow:auto}
table{border-collapse:collapse;width:100%;white-space:nowrap;text-align:right;font-size:13px}
thead th{font-size:12px;background:#f4f7fa;color:var(--mute)}
th,td{border-bottom:1px solid #e6edf2;padding:10px 14px}
th:first-child,td:first-child{text-align:left;padding-left:20px}
td:last-child,th:last-child{padding-right:20px}
tr:last-child td{border-bottom:0}
tr.active{background:#f1f7fb}
td.ce,td.pe{font-weight:650}
td button{border:0;background:none;padding:1px 0;border-radius:2px;font-weight:500}
td button:hover{text-decoration:underline;text-underline-offset:4px}
th:last-child,td:last-child{font-size:12px}
.note{padding:12px 20px;border-top:1px solid var(--line);background:#f9fbfc}
.foot{padding:12px 0 3px;gap:8px}
#warning{margin:0 0 12px;color:#873c03;background:#fff3d9;border-radius:6px;padding:10px}
#warning:empty{display:none}
#running{padding:14px 16px;background:#f4f8fa;border-radius:9px;margin-top:14px;gap:8px}
#running strong{font-size:16px}#running b{font-weight:650}#running[hidden]{display:none}
details{color:#455c6d;margin-top:12px;font-size:13px}
summary{cursor:pointer;font-weight:600}details p{margin:8px 0}
#importBox{margin-bottom:12px}#importBox input{border:1px solid var(--line);padding:7px 8px;border-radius:7px;width:105px}
#series{max-width:100%}#load{position:absolute;width:1px;height:1px;opacity:0}
@media(max-width:930px){.metric{padding:0 11px}.metric strong{font-size:20px}.pad{padding:14px}.tag{font-size:10px}.group button{padding:7px 9px}}
@media(max-width:710px){main{padding:0 10px 18px;margin-top:12px}.top{gap:9px}.cluster{gap:8px}.top h1{font-size:22px}.metrics{grid-template-columns:1fr 1fr;gap:14px 0;padding:12px 0;margin-top:12px}.metric:nth-child(3){padding:0;border:0}.metric{min-width:0}.metric strong{font-size:20px}.metric small{font-size:10px;letter-spacing:.5px}.metric em{font-size:11px}.pad{padding:12px}.settings{gap:9px}.group button{padding:6px 8px}.group{gap:1px}#measure{width:100%}.headline{gap:4px}.chartMeta{gap:4px}.chartMeta h2{font-size:14px}.chartMeta span{font-size:11px}.nav{gap:5px}.nav button{padding:5px 7px}.nav .timebox{min-width:0;font-size:11px;padding:5px 7px}th,td{padding:8px 10px;font-size:12px}th:first-child,td:first-child{padding-left:12px}td button{font-size:12px}.note{padding:10px 12px}#standalone .meta{font-size:11px}.meta,.hint{font-size:11px}}
@media print{body{background:white}.nav,button#reset,label.btn{display:none}.card{break-inside:avoid}*{print-color-adjust:exact}}
</style></head>
<body>
<main>
<header id="standalone" class="top">
 <div class="cluster"><span class="logo"><i></i><i></i><i></i></span><h1>NIFTY Flow</h1><span id="tag" class="tag">Snapshot</span></div>
 <div class="cluster"><button id="reset" hidden>Reset</button><label class="btn">Load history or NSE JSON<input type="file" multiple id="load" accept=".json,application/json"></label></div>
</header>
<div class="card pad" id="importBox" hidden>
<div class="cluster">
<label>Day / expiry <select id="series"></select></label>
<label>Units per volume and OI entry <input id="lots" type="number" step="1" min="1" max="100000" placeholder="Units"></label>
</div><div id="unitHelp" class="hint"></div></div>
<div id="warning" role="status"></div>
<section class="card pad" aria-label="CE and PE history">
<div class="spread" style="margin-bottom:13px"><span class="eyebrow" id="context">NIFTY 50</span><span class="meta" id="session"></span></div>
<div class="settings">
<div class="group" id="measure" aria-label="Bar measure">
<button data-m="turn">Turnover</button><button data-m="net">Net OI value</button><button data-m="added">Added</button><button data-m="released">Released</button>
</div>
<div class="controls">
<select id="book" aria-label="Order book comparison">
<option value="">Order book</option>
<option value="buy">Total buy qty</option><option value="sell">Total sell qty</option>
<option value="bid">Best bid qty</option><option value="ask">Best ask qty</option>
<option value="buyOrders">Buy orders</option><option value="sellOrders">Sell orders</option>
</select>
<div class="group" id="period" aria-label="Bar interval"><button data-p="0">Tick</button><button data-p="60">1m</button><button data-p="180">3m</button><button data-p="300">5m</button></div>
</div></div>
<div class="metrics">
<div class="metric"><small id="leaderTitle">Higher turnover</small><strong id="leader"></strong><em id="gap"></em></div>
<div class="metric"><small class="ce"><i class="dot"></i>Calls / CE</small><strong id="ce" class="ce"></strong><em id="ceNote"></em></div>
<div class="metric"><small class="pe"><i class="dot"></i>Puts / PE</small><strong id="pe" class="pe"></strong><em id="peNote"></em></div>
<div class="metric"><small>NIFTY 50 spot</small><strong id="spot"></strong><em id="spotMove"></em></div>
</div>
<div class="chartMeta"><h2 id="chartTitle"></h2><div class="cluster"><span class="ce"><i class="dot"></i>CE</span><span class="pe"><i class="dot"></i>PE</span><span class="meta" id="unit"></span></div></div>
<svg id="bars" role="img" aria-label="Overlapping call and put columns above a separate NIFTY spot line"></svg>
<div class="nav">
<button id="prev" aria-label="Previous bar">‹</button>
<div class="timebox" id="focusTime"></div>
<input type="range" id="scrub" min="0" value="0" max="0" step="1" aria-label="Select time">
<button id="next" aria-label="Next bar">›</button>
<button id="latest">Latest</button>
</div>
<div id="coverage" class="hint"></div>
<div id="running" class="spread">
<div><b>Estimated turnover since first reading</b><div id="runRange" class="meta"></div></div>
<div class="cluster"><b class="ce" id="runCE"></b><b class="pe" id="runPE"></b><strong id="runTotal"></strong></div>
</div>
</section>
<section class="card" id="tableBox">
<div class="spread pad"><h2>Call and put totals</h2><span class="meta" id="totalTime"></span></div>
<div class="sheet"><table aria-label="Estimated premium and displayed order totals">
<thead><tr><th>Measure</th><th class="ce">CE</th><th class="pe">PE</th><th>Combined</th><th>Higher</th><th>Paired strikes</th></tr></thead>
<tbody id="rows"></tbody></table></div>
<div class="note">Best bid and ask sizes are displayed quantities at the best quoted prices. Total quantities appear only if supplied. Neither shows how many people traded.</div>
</section>
<div class="foot"><span id="historyNote"></span><span>All times IST</span></div>
<details><summary>How to read the bars</summary>
<p>Turnover estimates the premium traded once, using the increase in volume at each strike times its current last price and unit multiplier. The first reading sets a baseline. There is no trade-by-trade price or buyer-initiator information here.</p>
<p>Added and released values price positive and negative changes in open interest at the latest premium. Net OI value subtracts released from added. Each open contract has a buyer and a seller. These estimates describe changes in outstanding positions. Exact net cash flow and unique participant counts are unavailable.</p>
<p>Each green and red pair uses matching strikes. Missing prices on changing contracts, absent inputs and volume resets reduce coverage. A dash means unavailable. Compare the coverage counts before relying on a lead. The spot line describes observed direction and cannot forecast the next move.</p>
<p>The running total sums available interval estimates through the selected time. Partial totals omit unavailable intervals or strikes. Time bars group observations by their ending time. Amounts add within a bar. Quantities, order counts and spot use its last observation. Gaps are not filled with synthetic quotes. Large gaps can concentrate activity in the next observed bar.</p>
</details>
</main>
<script id="dataset" type="application/json">__DATA__</script>
<script>
'use strict';
const embedded=__EMBED__;
if(embedded)document.body.classList.add('embed');
const $=id=>document.getElementById(id);
const word=(id,str)=>{$(id).textContent=str};
const raw=JSON.parse($('dataset').textContent);
let data=raw, key='turn', period=180, groups=[], pos=0, viewStart=0, viewCount=0, chartGeometry=null;
const names={turn:'Estimated premium turnover',added:'OI added at last price',released:'OI released at last price',net:'Net OI value change',buy:'Total buy quantity',sell:'Total sell quantity',bid:'Best bid quantity',ask:'Best ask quantity',buyOrders:'Buy orders, top 5',sellOrders:'Sell orders, top 5'};
const short={turn:'Turnover',added:'OI added',released:'OI released',net:'Net OI value',buy:'Buy quantity',sell:'Sell quantity',bid:'Best bid',ask:'Best ask',buyOrders:'Buy orders',sellOrders:'Sell orders'};
const money=k=>['turn','added','released','net'].includes(k);
const numeric=x=>typeof x==='number' && Number.isFinite(x);
const seconds=t=>t.split(':').reduce((v,x)=>v*60+Number(x),0);
const fmt=(v,n=0)=>numeric(v)?v.toLocaleString('en-IN',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
function rupees(x){
 if(!numeric(x))return '—';
 const a=Math.abs(x),div=a>=1e7?1e7:a>=1e5?1e5:1;
 return (x<0?'−':'')+'₹'+fmt(a/div,div>1||a<100?2:0)+(div===1e7?' Cr':div===1e5?' L':'');
}
const value=(k,x)=>money(k)?rupees(x):fmt(x);
function labelDate(s){return new Date(s+'T12:00:00Z').toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'})}
function validate(d){
 if(typeof d.source!=="string"||d.source.length>100||d.version!==1||!Array.isArray(d.points)||!d.points.length||d.points.length>10000||!Number.isInteger(d.multiplier)||d.multiplier<1||d.multiplier>100000)throw Error();
 for(const t of [d.day,d.expiry])if(!/^\d{4}-\d\d-\d\d$/.test(t)||Number.isNaN(Date.parse(t)))throw Error();
 let last=-1;
 for(const p of d.points){
  if(typeof p.time!=='string'||!/^([01]\d|2[0-3]):[0-5]\d:[0-5]\d$/.test(p.time)||seconds(p.time)<=last||!numeric(p.spot)||p.spot<=0||p.spot>1e9||!Number.isInteger(p.n)||p.n<1||!Number.isInteger(p.diffN)||p.diffN<1||(p.secs!==null&&!numeric(p.secs)))throw Error();
  last=seconds(p.time);
  for(const k of Object.keys(names)){
   const a=p[k];if(!Array.isArray(a)||a.length!==3||!Number.isInteger(a[2])||a[2]<0||a[2]>p.n||!a.slice(0,2).every(x=>a[2]===0?x===null:numeric(x)&&Math.abs(x)<1e32))throw Error();
  }
 }
}
function bucket(){
 const out=[];
 for(const p of data.points){
  const slot=period?Math.ceil(seconds(p.time)/period):seconds(p.time);
  if(!out.length||out.at(-1).slot!==slot)out.push({slot,list:[]});
  out.at(-1).list.push(p);
 }
 let ce=0,pe=0,count=0,partial=false;
 for(const g of out){
  for(const t of g.list){
   if(t.secs===null)continue;
   if(t.turn[2]<t.diffN)partial=true;
   if(t.turn[2]){count++;ce+=t.turn[0]*data.multiplier;pe+=t.turn[1]*data.multiplier}
  }
  g.running={ce,pe,count,partial};
  const p=g.list.at(-1);g.spot=p.spot;g.time=p.time;g.n=p.n;
  g.maxGap=Math.max(...g.list.map(t=>t.secs||0));
  g.elapsed=g.list.reduce((s,t)=>s+(t.secs||0),0);
  for(const k of Object.keys(names)){
   if(!money(k)){g[k]=[...p[k],p.n];continue}
   const items=g.list.filter(t=>t.secs!==null);
   if(!items.length||data.moneyEnabled===false||items.some(t=>!t[k][2])){g[k]=[null,null,0,p.diffN];continue}
   const cov=items.reduce((worst,x)=>x[k][2]/x.diffN < worst[k][2]/worst.diffN ? x:worst);
   g[k]=[0,1].map(i=>items.reduce((s,t)=>s+t[k][i]*data.multiplier,0)).concat([cov[k][2],cov.diffN]);
  }
 }
 groups=out;
}
function firstMetric(){
 const k=Object.keys(names).find(k=>groups.some(g=>numeric(g[k][0])));
 return k||(data.moneyEnabled===false?'bid':'turn');
}
function lead(a,b){
 if(!numeric(a)||!numeric(b))return '—';
 if(Math.abs(a-b)<1e-6)return 'Tie';
 return a>b?'CE':'PE';
}
function drawInfo(){
 const g=groups[pos],pair=g[key],a=pair[0],b=pair[1],winner=lead(a,b),valid=numeric(a)&&numeric(b);
 const longGap=money(key)&&period&&g.maxGap>period;
 word('leaderTitle',longGap?'Longer observation':'Higher '+short[key].toLowerCase());
 word('leader',winner==='—'?'Unavailable':winner==='Tie'?'Equal':winner+(longGap?' · gap':pair[2]===pair[3]?' leads':' (partial)'));
 $('leader').className=winner==='CE'?'ce':winner==='PE'?'pe':'';
 word('gap',valid?value(key,Math.abs(a-b))+' gap':g.elapsed===0&&money(key)?'First reading':'Missing fields');
 word('ce',value(key,a));word('pe',value(key,b));
 for(const [label,v] of [['ce',a],['pe',b],['gap',valid?Math.abs(a-b):null]]){
  $(label).title=money(key)&&numeric(v)?'₹'+fmt(v,2):'';
 }
 for(const [side,v] of [['ce',a],['pe',b]]){
  const s=valid&&key!=='net'&&a+b>0?fmt(100*v/(a+b),1)+'% of total':numeric(v)?v>0?'Positive':v<0?'Negative':'No change':'No reading';
  word(side+'Note',s)
 }
 const ref=groups[pos-1]?.spot??data.points[0].spot,delta=g.spot-ref;
 word('spot',fmt(g.spot,2));
 word('spotMove',g.elapsed?(delta>0?'+':'')+fmt(delta,2)+' pts in '+g.elapsed+'s':'First reading');
 word('chartTitle',names[key]);
 word('focusTime',g.time+' IST');
 word('totalTime',g.time+' IST'+(g.elapsed?'  /  '+g.elapsed+'s observed':'  /  baseline'));
 word('coverage',(pair[2]?'Paired strikes '+pair[2]+' of '+pair[3]+'. ':'')+
  (money(key)?g.elapsed===0?'The first reading sets the baseline. The next comparable reading starts the history.':g.elapsed+'s measured. '+(period&&g.elapsed!==period?'Partial or irregular interval. ':'')+'Estimated values use the latest premium.':'Latest order book within this bar.')+
  (longGap?' Includes an observation longer than this bar. Switch to Tick to see actual elapsed times.':'')+
  (pair[2]<pair[3]&&pair[2]>0?' Partial coverage.':''));
 const run=g.running;
 $('running').hidden=!run.count||data.moneyEnabled===false;
 word('runRange',data.points[0].time+' – '+g.time+' IST'+(run.partial?' · Partial coverage':''));
 for(const [id,caption,v] of [['runCE','CE ',run.ce],['runPE','PE ',run.pe],['runTotal','Total ',run.ce+run.pe]]){
  word(id,caption+rupees(v)); $(id).title='₹'+fmt(v,2);
 }
 $('scrub').value=pos;$('prev').disabled=pos===0;$('latest').disabled=$('next').disabled=pos===groups.length-1;
 const rows=[];
 for(const k of Object.keys(names)){
  if(!money(k)&&!groups.some(b=>b[k][2]))continue;
  const [c,p,n,N]=g[k],w=lead(c,p),total=numeric(c)&&numeric(p)?c+p:null;
  const td=x=>'<td'+(money(k)&&numeric(x)?' title="₹'+fmt(x,2)+'"':'')+'>'+value(k,x)+'</td>';
  rows.push('<tr class="'+(k===key?'active':'')+'"><td><button data-show="'+k+'">'+names[k]+'</button></td>'+
   td(c).replace('<td','<td class="ce"')+td(p).replace('<td','<td class="pe"')+td(total)+
   '<td class="'+(w==='CE'?'ce':w==='PE'?'pe':'')+'">'+w+'</td><td>'+(n?n+' / '+N:'—')+'</td></tr>');
 }
 $('rows').innerHTML=rows.join('');
}

function drawChart(){
 const svg=$('bars'),w=Math.round(svg.getBoundingClientRect().width);
 if(w<40)return;
 const h=w<600?300:324,left=w<600?53:68,right=8,top=16,bottom=h-101,spotTop=h-67,spotEnd=h-38;
 svg.setAttribute('viewBox','0 0 '+w+' '+h);svg.setAttribute('height',h);
 viewCount=Math.min(groups.length,Math.max(5,Math.floor((w-left-right)/23)));
 if(pos<viewStart||pos>=viewStart+viewCount||viewStart+viewCount>groups.length)viewStart=Math.max(0,Math.min(groups.length-viewCount,pos-Math.floor(viewCount/2)));
 const windowed=groups.slice(viewStart,viewStart+viewCount);
 const dx=(w-left-right)/viewCount,bar=Math.min(40,dx*.51);
 const samples=windowed.flatMap(g=>g[key].slice(0,2)).filter(numeric);
 const max=Math.max(0,...samples),min=Math.min(0,...samples),abs=Math.max(max,-min);
 const sym=key==='net';
 const div=abs>=1e7?1e7:abs>=1e5?1e5:abs>5000?1000:1;
 const unit=(money(key)?'₹':'')+(div===1e7?' Cr':div===1e5?' L':div===1000?' K':money(key)?'':key.endsWith('Orders')?'Orders':'Qty');
 word('unit',unit);
 const target=(abs||1)/(sym?2:4),factor=10**Math.floor(Math.log10(target));
 const step=([1,1.25,1.5,2,2.5,3,4,5,6,8,10].find(x=>x*factor>=target-1e-10)||10)*factor;
 const hi=step*(sym?2:4),lo=sym?-hi:0;
 const y=v=>bottom-(v-lo)*(bottom-top)/(hi-lo),zero=y(0);
 const cx=i=>left+dx*(i+.5);
 const spots=windowed.map(g=>g.spot),smin=Math.min(...spots),smax=Math.max(...spots);
 const sy=v=>smax===smin?(spotTop+spotEnd)/2:spotEnd-(v-smin)*(spotEnd-spotTop)/(smax-smin);
 chartGeometry={left,dx};
 const markup=['<rect x="'+(cx(pos-viewStart)-dx*.48)+'" y="4" width="'+dx*.96+'" height="'+(spotEnd+3)+'" rx="5" fill="#edf4f8"/>'];
 function line(x1,y1,x2,y2,color,wide=1){
  markup.push('<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+color+'" stroke-width="'+wide+'"/>')
 }
 function label(x,y,t,a='middle',focus=false){markup.push('<text x="'+x+'" y="'+y+'" text-anchor="'+a+'" class="'+(focus?'focus':'')+'">'+t+'</text>')}
 for(let i=0;i<5;i++){
  const tick=lo+i*step;
  line(left,y(tick),w-right,y(tick),tick===0?'#adc3d0':'#e3ebf0');
  const exact=tick/div;
  label(left-8,y(tick)+4,Math.abs(exact)<1e-8?'0':Number(exact.toPrecision(4)).toLocaleString('en-IN',{maximumFractionDigits:4}),'end')
 }
 const skip=Math.max(1,Math.ceil(59/dx));
 let path='';
 for(let i=0;i<viewCount;i++){
  const g=windowed[i],x=cx(i),active=i===pos-viewStart;
  const [a,b]=g[key];
  if(numeric(a)&&numeric(b)){
   for(const [v,x0,color] of [[a,x-bar*.84,'#09a76a'],[b,x-bar*.16,'#ef4357']]){
    const height=Math.abs(y(v)-zero),radius=Math.min(3,bar*.17,height*.22);
    markup.push('<rect class="column" x="'+x0+'" y="'+Math.min(y(v),zero)+'" width="'+bar+'" height="'+height+'" rx="'+radius+'" fill="'+color+'" opacity="'+(active?1:.9)+'" stroke="white" stroke-width="0.8"><title>'+value(key,v)+'</title></rect>');
   }
  }else if(samples.length){label(x,zero-6,'–')}
  if(i%skip===0&&(i!==viewCount-1||dx>50))label(Math.min(w-23,x),h-12,period?g.time.substring(0,5):g.time,'middle',active);
  path+=(i?'L':'M')+x+' '+sy(g.spot)+' ';
 }
 if(!samples.length){
  const text=data.moneyEnabled===false&&money(key)?'Select source units to enable ₹ values':money(key)&&groups.length===1?'Waiting for a second reading':'No paired data for this measure';
  label((w+left-right)/2,(top+bottom)/2,text,'middle',true);
 }
 line(left,spotTop-15,w-right,spotTop-15,'#cedce6');
 label(left-9,spotTop+8,'NIFTY','end',true);label(left-9,spotEnd,'spot','end');
 markup.push('<path d="'+path+'" stroke="#3667cd" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>');
 markup.push('<circle cx="'+cx(pos-viewStart)+'" cy="'+sy(groups[pos].spot)+'" r="4.1" fill="#3667cd" stroke="white" stroke-width="1.5"/>');
 svg.innerHTML=markup.join('');
}
function focus(i){pos=Math.max(0,Math.min(groups.length-1,i));drawInfo();drawChart()}
const pref='nifty-flow-v1-'+raw.source+'-'+raw.day+'-'+raw.expiry;
function remember(){
 if(!embedded)return;
 try{sessionStorage.setItem(pref,JSON.stringify({period,key,time:pos===groups.length-1?null:groups[pos].time}))}catch{}
}
function measure(k){
 if(!money(k)&&!groups.some(b=>b[k][2]))k=firstMetric();
 key=k;
 for(const btn of $('measure').children)btn.setAttribute('aria-pressed',String(btn.dataset.m===key));
 $('book').value=money(key)?'':key;
 focus(pos)
}
function display(start=true){
 const last=data.points.at(-1);
 word('tag',data===raw?data.source:data.source==='Fictional replay'?'Fictional replay':'Loaded snapshot');
 word('context','NIFTY 50   /   '+labelDate(data.day)+'   /   Expiry '+labelDate(data.expiry));
 word('session',data.points.length+' readings   ·   '+data.points[0].time+' – '+last.time+' IST');
 word('warning',data.stale?'Refresh failed. This is the last recorded history.':'');
 word('historyNote',(data.moneyEnabled===false?'Price estimates disabled until units are supplied.':'Volume and OI multiplier × '+data.multiplier+'.')+' Select a bar or move the slider to inspect earlier readings.');
 bucket();
 for(const opt of $('book').options){
   if(!opt.value)continue;
   opt.hidden=opt.disabled=!groups.some(g=>g[opt.value][2]);
 }
 $('book').disabled=![...$('book').options].some(o=>o.value&&!o.disabled);
 if(start){
  key=groups.some(g=>numeric(g.turn[0]))?'turn':firstMetric();
 }
 for(const btn of $('period').children)btn.setAttribute('aria-pressed',String(+btn.dataset.p===period));
 $('scrub').max=groups.length-1;
 pos=groups.length-1;viewStart=Math.max(0,groups.length-1);
 measure(key);
}
for(const btn of $('measure').children)btn.onclick=()=>measure(btn.dataset.m);
for(const btn of $('period').children)btn.onclick=()=>{
 const prior=pos===groups.length-1?null:groups[pos].time;
 period=Number(btn.dataset.p);display(false);
 if(prior){const next=groups.findIndex(g=>g.time>=prior);if(next>=0)focus(next)}
};
$('book').onchange=e=>{if(e.target.value)measure(e.target.value);else measure('turn')};
$('rows').onclick=e=>{const btn=e.target.closest('button[data-show]');if(btn){measure(btn.dataset.show);$('chartTitle').scrollIntoView({block:'nearest'})}};
$('scrub').oninput=e=>focus(Number(e.target.value));
$('next').onclick=()=>focus(pos+1);$('prev').onclick=()=>focus(pos-1);$('latest').onclick=()=>focus(groups.length-1);
$('bars').onclick=e=>{
 if(!chartGeometry)return;
 const x=e.clientX-$('bars').getBoundingClientRect().left;
 focus(viewStart+Math.min(viewCount-1,Math.max(0,Math.floor((x-chartGeometry.left)/chartGeometry.dx))));
};
// Convert local NIFTY records to the same compact structure as the Python adapter.
// Only the standalone viewer exposes these controls. Files remain in the current page.
let sessions=new Map();
function parseNumber(value,positive=false){
 const str=String(value??'').trim().replaceAll(',','');
 if(!positive&&/^(?:|—|-|na|n\/a|null)$/i.test(str))return null;
 if(!/^\d+(?:\.\d+)?$/.test(str)||Number(str)>1e12||(positive&&Number(str)<=0))throw Error();
 return Number(str);
}
function asDay(s){
 const m=/^(\d{1,2})-([A-Za-z]{3})-(\d{4})$/.exec(String(s));
 if(m){
  const n='jan feb mar apr may jun jul aug sep oct nov dec'.split(' ').indexOf(m[2].toLowerCase())+1;
  s=m[3]+'-'+String(n).padStart(2,'0')+'-'+m[1].padStart(2,'0');
 }
 if(typeof s!=='string'||!/^\d{4}-\d\d-\d\d$/.test(s)||new Date(s+'T00:00:00Z').toISOString().slice(0,10)!==s)throw Error();
 return s;
}
function leg(d){
 if(d.underlying&&!['NIFTY','NIFTY 50'].includes(String(d.underlying).trim().toUpperCase()))throw Error();
 return {oi:parseNumber(d.openInterest),volume:parseNumber(d.totalTradedVolume),
   ltp:parseNumber(d.lastPrice),bid:parseNumber(d.bidQty),ask:parseNumber(d.askQty),
   buy:parseNumber(d.totalBuyQuantity),sell:parseNumber(d.totalSellQuantity)};
}
function processRecords(inputs){
 const parsed=new Map();
 for(const doc of inputs){
  const {timestamp,underlyingValue,data:rows,expiryDates}=doc.records;
  const stamp=/^(\S+?)[ T]([01]\d|2[0-3]):([0-5]\d):([0-5]\d)(?: IST|\+05:30)?$/.exec(timestamp);
  if(!stamp||!Array.isArray(rows)||!rows.length)throw Error();
  const day=asDay(stamp[1]),time=stamp.slice(2).join(':'),spot=parseNumber(underlyingValue,true);
  for(const r of rows){
   const expiries=new Set([r.expiryDate,r.CE?.expiryDate,r.PE?.expiryDate].filter(Boolean).map(asDay));
   if(!expiries.size&&expiryDates?.length===1)expiries.add(asDay(expiryDates[0]));
   if(expiries.size!==1)throw Error();
   const expiry=[...expiries][0],id=day+' / '+expiry;
   if(day>expiry)throw Error();
   if(!parsed.has(id))parsed.set(id,{day,expiry,frames:new Map(),sample:!!doc.example});
   const obj=parsed.get(id);
   if(obj.sample!==!!doc.example)throw Error();
   if(!obj.frames.has(time))obj.frames.set(time,{spot,time,rows:new Map()});
   const frame=obj.frames.get(time),strike=parseNumber(r.strikePrice,true);
   if(frame.spot!==spot||frame.rows.has(strike)||frame.rows.size>=2500)throw Error();
   frame.rows.set(strike,[leg(r.CE||{}),leg(r.PE||{})]);
  }
 }
 if(!parsed.size)throw Error();
 return parsed;
}
function point(frame,before){
 const p={time:frame.time,spot:frame.spot,n:frame.rows.size,
   diffN:new Set([...frame.rows.keys(),...(before?[...before.rows.keys()]:[])]).size,
   secs:before?seconds(frame.time)-seconds(before.time):null};
 for(const k of Object.keys(names))p[k]=[0,0,0];
 function collect(k,pair){
  if(pair.every(numeric)){p[k][0]+=pair[0];p[k][1]+=pair[1];p[k][2]++}
 }
 for(const [strike,legs] of frame.rows){
  for(const k of ['buy','sell','bid','ask'])collect(k,legs.map(l=>l[k]));
  const old=before?.rows.get(strike);
  if(!old)continue;
  for(const field of ['oi','volume']){
   const amounts=legs.map((l,i)=>{
    if(l[field]===null||old[i][field]===null)return null;
    const v=l[field]-old[i][field];
    if((v<0&&field==='volume')||(v!==0&&!l.ltp))return null;
    return v*(l.ltp||0);
   });
   if(!amounts.every(numeric))continue;
   if(field==='volume')collect('turn',amounts);
   else{
    collect('added',amounts.map(v=>Math.max(0,v)));
    collect('released',amounts.map(v=>Math.max(0,-v)));
    collect('net',amounts);
   }
  }
 }
 for(const k of Object.keys(names)){
  if(!p[k][2])p[k]=[null,null,0];
  else for(const i of [0,1])p[k][i]=+p[k][i].toFixed(5);
 }
 return p;
}
function showRecords(){
 const series=sessions.get($('series').value);
 if(!series)return;
 const ordered=Array.from(series.frames.values()).sort((a,b)=>seconds(a.time)-seconds(b.time));
 const m=Number($('lots').value);
 const enabled=Number.isInteger(m)&&m>0&&m<=100000;
 const result={version:1,day:series.day,expiry:series.expiry,source:series.sample?'Fictional replay':'Imported snapshot',
   multiplier:enabled?m:1,moneyEnabled:enabled,stale:false,points:ordered.map((f,i)=>point(f,ordered[i-1]))};
 validate(result);data=result;display();
 $('tag').textContent=series.sample?'Fictional replay':'Saved NSE data';
 $('unitHelp').textContent=(enabled?'':'Enter 1 for individual units or the correct lot size for contracts. ')+
   (ordered.length<2?'Select two or more snapshot times together to measure changes.':'Files stay in your browser.');
}
$('series').onchange=()=>{$('lots').value='';showRecords()};
$('lots').oninput=()=>showRecords();
$('load').onchange=async e=>{
 const files=[...e.target.files];if(!files.length)return;
 try{
  if(files.reduce((sum,f)=>sum+f.size,0)>12*1024*1024)throw Error();
  const inputs=(await Promise.all(files.map(async f=>JSON.parse((await f.text()).replace(/^\uFEFF/,''))))).flat();
  if(inputs.length===1&&inputs[0].version===1){
   const candidate=inputs[0];validate(candidate);
   data=candidate;display();$('importBox').hidden=true;sessions.clear();
  }else{
   const parsed=processRecords(inputs);
   const choices=[...parsed.keys()].sort();
   for(const series of parsed.values())if(series.frames.size>10000||[...series.frames.values()].some(f=>f.spot>1e9))throw Error();
   sessions=parsed;
   $('series').replaceChildren(...choices.map(id=>new Option(id,id)));
   $('series').value=choices.find(id=>id.startsWith(choices.at(-1).slice(0,10)));
   $('lots').value='';
   $('importBox').hidden=false;showRecords();
  }
  $('reset').hidden=false;
 }catch{word('warning','Choose one exported History JSON or NIFTY records JSON snapshots with distinct times, up to 12 MB total.')}
 e.target.value='';
};
$('reset').onclick=()=>{data=raw;display();$('reset').hidden=true;$('importBox').hidden=true;sessions.clear()};
validate(raw);
let saved=null;
if(embedded){
 try{saved=JSON.parse(sessionStorage.getItem(pref))}catch{}
 if([0,60,180,300].includes(saved?.period))period=saved.period;
}
display();
if(saved && Object.hasOwn(names,saved.key) && !(data.moneyEnabled===false&&money(saved.key))){
 measure(saved.key);
 const index=groups.findIndex(g=>g.time===saved.time);
 if(index>=0)focus(index);
}
for(const type of ['click','input','change'])document.addEventListener(type,e=>{
 if(e.target.closest('button,#book,#bars,#scrub')||type==='click')remember()
});
window.addEventListener('resize',drawChart);
</script></body></html>

"""

# All money is stored in INR. Positive and released OI amounts are magnitudes.
KEYS = ("turn", "added", "released", "net", "buy", "sell", "bid", "ask", "buyOrders", "sellOrders")
BOOK = (
    ("buy", "buy_qty"),
    ("sell", "sell_qty"),
    ("bid", "bid_qty"),
    ("ask", "ask_qty"),
    ("buyOrders", "buy_orders"),
    ("sellOrders", "sell_orders"),
)


def key(frame):
    return (frame.origin, frame.expiry, frame.stamp.date(), frame.clock_kind)


def snapshot(frame, previous=None):
    """Keep the current full-chain baseline separate from the user's display filter."""
    if previous is not None and (key(frame) != key(previous) or frame.stamp <= previous.stamp):
        previous = None
    old = {r.strike: r for r in previous.rows} if previous else {}
    return {
        "time": frame.stamp.strftime("%H:%M:%S"),
        "spot": frame.spot,
        "n": len(frame.rows),
        "diffN": len(set(old).union(r.strike for r in frame.rows)),
        "secs": int(
            (frame.stamp.replace(microsecond=0) - previous.stamp.replace(microsecond=0)).total_seconds()
        )
        if previous
        else None,
        **compare(frame.rows, old),
    }


def compare(rows, prior):
    """Never compare one side on a wider strike universe than its counterpart."""
    sums = {k: [0.0, 0.0, 0] for k in KEYS}

    def collect(name, a, b):
        pair = sums[name]
        pair[0] += a
        pair[1] += b
        pair[2] += 1

    for row in rows:
        for k, attr in BOOK:
            a, b = getattr(row.ce, attr), getattr(row.pe, attr)
            if a is not None and b is not None:
                collect(k, a, b)
        prev = prior.get(row.strike)
        if prev is None:
            continue
        legs = [(row.ce, prev.ce), (row.pe, prev.pe)]
        # A zero increment costs zero even for strikes with no print.
        for raw, kind in (("oi", "oi"), ("volume", "turn")):
            values = []
            for new, was in legs:
                x, y = getattr(new, raw), getattr(was, raw)
                if x is None or y is None or (kind == "turn" and x < y):
                    break
                if x != y and (new.ltp is None or new.ltp <= 0):
                    break
                values.append((x - y) * (new.ltp or 0))
            if len(values) != 2:
                continue
            if kind == "turn":
                collect(kind, *values)
            else:
                collect("added", *(max(0, v) for v in values))
                collect("released", *(max(0, -v) for v in values))
                collect("net", *values)
    return {k: [round(a, 5), round(b, 5), n] if n else [None, None, 0] for k, (a, b, n) in sums.items()}


def replay(frames):
    ordered = sorted(frames, key=lambda f: f.stamp)
    if not ordered:
        return []
    out = []
    prev = None
    for frame in ordered:
        if key(frame) != key(ordered[-1]):
            continue
        if prev and frame.stamp.replace(microsecond=0) == prev.stamp.replace(microsecond=0):
            raise ValueError("Duplicate timestamp in history.")
        out.append(snapshot(frame, prev))
        prev = frame
    return out


def pack(points, day, expiry, source, multiplier, stale=False):
    enabled = multiplier is not None
    if not enabled:
        multiplier = 1
        points = [dict(p, **{k: [None, None, 0] for k in KEYS[:4]}) for p in points]
    if not math.isfinite(multiplier) or not 1 <= multiplier <= 100000 or int(multiplier) != multiplier:
        raise ValueError("Invalid premium quantity multiplier.")
    if not points:
        raise ValueError("Empty history.")
    return {
        "version": 1,
        "day": str(day),
        "expiry": str(expiry),
        "source": source,
        "moneyEnabled": enabled,
        "multiplier": int(multiplier),
        "stale": bool(stale),
        "points": points,
    }


def payload_json(data):
    return (
        json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )


def render(data, embedded=True):
    source = DASHBOARD_TEMPLATE
    return source.replace("__EMBED__", "true" if embedded else "false").replace(
        "__DATA__", payload_json(data)
    )


def history_csv(data):
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(
        [
            "date_ist",
            "time_ist",
            "expiry",
            "spot",
            "elapsed_seconds",
            "strikes",
            "interval_strikes",
            "units_per_volume_and_oi",
        ]
        + [
            k + suffix
            for k in KEYS
            for suffix in (
                ("_ce_inr", "_pe_inr", "_paired") if k in KEYS[:4] else ("_ce", "_pe", "_paired")
            )
        ]
    )
    for p in data["points"]:
        values = [
            data["day"],
            p["time"],
            data["expiry"],
            p["spot"],
            p["secs"],
            p["n"],
            p["diffN"],
            data["multiplier"] if data["moneyEnabled"] else None,
        ]
        for k in KEYS:
            a, b, n = p[k]
            scale = data["multiplier"] if k in KEYS[:4] else 1
            values.extend([None if x is None else round(x * scale, 5) for x in (a, b)] + [n])
        w.writerow(values)
    return buf.getvalue().encode("utf-8-sig")

# 1. Edit defaults here. No market network requests are made here.
IST = timezone(timedelta(hours=5, minutes=30), "IST")

DEFAULT_RANGE = 500
WINDOWS = [150, 250, 500, 750, 1000, 1500, 0]
DEFAULT_CE, DEFAULT_PE = 128.0, 128.0
MAX_UPLOAD = 24 * 1024 * 1024
DEMO_DAY = date(2026, 12, 28)
DEMO_EXPIRIES = (date(2026, 12, 29), date(2027, 1, 5))
DEMO_SPOTS = (
    25278.20,
    25287.55,
    25284.00,
    25293.80,
    25301.60,
    25308.15,
    25305.70,
    25317.40,
    25310.90,
    25316.25,
    25324.70,
    25337.50,
) + tuple(
    round(25330 + 3.3 * i + 21 * math.sin(i / 2.7) - 13 * math.sin(i / 1.55), 2) for i in range(49)
)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass(frozen=True)
class Leg:
    oi: float | None = None
    pct: float | None = None  # Change from provider baseline, never our previous poll
    ltp: float | None = None
    iv: float | None = None
    volume: float | None = None
    bid: float | None = None
    ask: float | None = None
    bid_qty: float | None = None
    ask_qty: float | None = None
    buy_qty: float | None = None
    sell_qty: float | None = None
    buy_orders: float | None = None
    sell_orders: float | None = None


@dataclass(frozen=True)
class Row:
    strike: float
    ce: Leg
    pe: Leg


@dataclass(frozen=True)
class Frame:
    expiry: date
    stamp: datetime  # aware, IST
    spot: float
    rows: tuple[Row, ...]  # full, sorted snapshot
    origin: str  # demo or file
    clock_kind: str = "snapshot"
    notice: str = ""


def now_ist():
    return datetime.now(IST)


def label_date(d):
    return f"{d.day:02d}-{MONTHS[d.month - 1]}-{d.year}"


def parse_date(s):
    s = str(s).strip()
    try:
        match = re.fullmatch(r"(\d{1,2})[- ]([a-zA-Z]{3})[- ](\d{4})", s)
        if match:
            dd, mon, year = match.groups()
            return date(int(year), MONTHS.index(mon.title()) + 1, int(dd))
        return date.fromisoformat(s)
    except ValueError:
        raise ValueError("Use YYYY-MM-DD or DD-Mon-YYYY for the expiry.") from None


def parse_time(s):
    s = str(s).strip().removesuffix(" IST")
    try:
        if re.match(r"^\d{1,2}-[A-Za-z]{3}-", s):
            day, tm = s.split(" ", 1)
            s = parse_date(day).isoformat() + "T" + tm
        if "T" not in s and " " not in s:
            raise ValueError
        dt = datetime.fromisoformat(s)
        return (dt if dt.tzinfo else dt.replace(tzinfo=IST)).astimezone(IST)
    except (ValueError, OverflowError):
        raise ValueError(
            "Snapshot time must contain both date and time, e.g. 2026-12-28 10:15:00."
        ) from None


def num(value, *, signed=False, required=False):
    if value is None or str(value).strip().lower() in ("", "-", "—", "null", "n/a", "na"):
        if required:
            raise ValueError("Spot and strike are required.")
        return None
    try:
        n = float(str(value).strip().replace(",", "").removesuffix("%"))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Check the numeric fields. Use blank cells for missing data.") from None
    if not math.isfinite(n) or abs(n) > 1e16 or (n < 0 and not signed):
        raise ValueError("Invalid value. Only changes can be negative and all values must be finite.")
    if required and n <= 0:
        raise ValueError("Spot and strike must be above zero.")
    return n


def ratio(a, b, multiplier=1):
    if a is None or b is None or b <= 0:
        return None
    value = multiplier * a / b
    return value if math.isfinite(value) else None


def percent(oi, change=None, prior=None):
    if oi is None:
        return None
    if prior is None and change is not None:
        prior = oi - change
    return None if prior is None else ratio(oi - prior, prior, 100)


def d_percent(row):
    a, b = row.ce.oi, row.pe.oi
    return None if a is None or b is None else ratio(a - b, a + b, 100)


def make_frame(expiry, stamp, spot, rows, origin, clock_kind="snapshot"):
    if not 0 < float(spot) <= 1e9:
        raise ValueError("Check the NIFTY 50 spot value.")
    ordered = tuple(sorted(rows, key=lambda r: r.strike))
    if not ordered:
        raise ValueError("No option rows for this expiry.")
    if len(ordered) > 2500 or len({r.strike for r in ordered}) != len(ordered):
        raise ValueError(
            "Too many rows or duplicate strikes. Supply one NIFTY chain per expiry and time."
        )
    if not any(r.ce != Leg() or r.pe != Leg() for r in ordered):
        raise ValueError("The option rows have no usable price, IV, volume or OI data.")
    if stamp.date() > expiry:
        raise ValueError("The snapshot date comes after expiry. Check the dates.")
    return Frame(expiry, stamp, num(spot, required=True), ordered, origin, clock_kind)


def previous_rows(frame, previous):
    if (
        previous
        and (frame.expiry, frame.origin, frame.stamp.date())
        == (previous.expiry, previous.origin, previous.stamp.date())
        and previous.stamp < frame.stamp
    ):
        return {r.strike: r for r in previous.rows}
    return {}


def delta(row, old, side):
    a = getattr(row, side).oi
    b = getattr(old, side).oi if old else None
    return None if a is None or b is None else a - b


def scope(frame, radius):
    rows = [r for r in frame.rows if not radius or abs(r.strike - frame.spot) <= radius]
    if not rows:
        raise ValueError("No strikes in this window. Select All strikes or check the supplied spot.")
    atm = min(rows, key=lambda r: abs(r.strike - frame.spot))
    return rows, atm


def peak(rows, side, classic=False):
    valid = [r for r in rows if getattr(r, side).oi is not None and (not classic or r.strike % 500 != 0)]
    return max(valid, key=lambda r: getattr(r, side).oi, default=None)


def paired_totals(rows):
    pairs = [r for r in rows if r.ce.oi is not None and r.pe.oi is not None]
    return len(pairs), sum(r.ce.oi for r in pairs), sum(r.pe.oi for r in pairs)


def nearest(rows, side, target, n=5):
    quotes = [r for r in rows if (getattr(r, side).ltp or 0) > 0]
    return sorted(quotes, key=lambda r: (abs(getattr(r, side).ltp - target), r.strike))[:n]


# 2. Providers. Each produces a Frame. All examples are invented, never live.
def demo(expiry, step):
    spot = DEMO_SPOTS[step]
    stamp = datetime.combine(DEMO_DAY, clock(10, 12), IST) + timedelta(seconds=step * 30)
    far = expiry != DEMO_EXPIRIES[0]

    def leg(k, call):
        sign = 1 if call else -1
        offset = k - spot
        x = (k - 25300) / 50
        hump = math.exp(-(((x - (3 if call else -3)) / 4.0) ** 2))
        baseline = 10500 + 64000 * hump + (28000 if k % 100 == 0 else 0)
        if k == (25500 if call else 25200):
            baseline += 166000
        baseline += 12000 * (1 + math.cos(x * 2.7 + sign))
        prior = int(baseline * (0.73 if far else 1))
        change = 0.12 + 0.38 * math.sin(0.68 * x + 1.6 * sign) + 0.04 * math.cos(2 * x + step / 2)
        oi = round(prior * (1 + change))
        width = 172 if not far else 353
        value = (math.hypot(offset, width) - sign * offset) / 2
        ltp = round(value * 20) / 20
        iv = round(13.25 + abs(x) * 0.39 + sign * 0.21 + 0.14 * math.cos(x + step), 2)
        activity = math.exp(-abs(x) / 3.3)
        volume = int(
            580000 * activity
            + sum(
                max(
                    0,
                    (
                        1650
                        + 770 * math.sin(t / 3.2 + 0.3)
                        + 550 * sign * math.sin(t / 4.7)
                        + 520 * sign * math.cos(t / 2.3)
                        + 440 * math.cos(t * 1.4 + x)
                    )
                    * activity
                    + 110,
                )
                for t in range(1, step + 1)
            )
        )
        pulse = math.sin(step / 4.7) * sign
        bq = round((15 + 235 * activity) * (1 + 0.32 * pulse + 0.24 * math.cos(0.8 * x + step)))
        aq = round((14 + 225 * activity) * (1 - 0.3 * pulse + 0.22 * math.sin(0.4 * x - step)))

        return Leg(
            oi,
            percent(oi, prior=prior),
            ltp,
            iv,
            volume,
            round(max(0, ltp - 0.10), 2),
            round(ltp + 0.10, 2),
            bq * 20,
            aq * 20,
            bq * 146,
            aq * 149,
            None,
            None,
        )

    return make_frame(
        expiry,
        stamp,
        spot,
        [Row(k, leg(k, True), leg(k, False)) for k in range(23300, 27301, 50)],
        "demo",
        "simulated",
    )


def nse_leg(data):
    data = data or {}
    oi = num(data.get("openInterest"))
    pct = num(data.get("pchangeinOpenInterest"), signed=True)
    if pct is None:
        pct = percent(oi, change=num(data.get("changeinOpenInterest"), signed=True))
    return Leg(
        oi,
        pct,
        num(data.get("lastPrice")),
        num(data.get("impliedVolatility")),
        num(data.get("totalTradedVolume")),
        num(data.get("bidprice", data.get("bidPrice"))),
        num(data.get("askPrice", data.get("askprice"))),
        num(data.get("bidQty")),
        num(data.get("askQty")),
        num(data.get("totalBuyQuantity")),
        num(data.get("totalSellQuantity")),
    )


def read_nse(blob):
    """Read one or several authorized records-format snapshots from disk."""
    payload = json.loads(blob.decode("utf-8-sig"))
    frames = []
    for doc in payload if isinstance(payload, list) else [payload]:
        if not isinstance(doc, dict) or "records" not in doc:
            raise ValueError(
                "Select NSE records JSON. For a chart export, open the HTML viewer and load History JSON."
            )
        data = doc["records"]
        if str(data.get("symbol") or "NIFTY").upper() not in ("NIFTY", "NIFTY 50"):
            raise ValueError("Only NIFTY 50 is supported.")
        stamp = parse_time(data["timestamp"])
        groups = {}
        for item in data["data"]:
            ce, pe = item.get("CE") or {}, item.get("PE") or {}
            for opt in (ce, pe):
                if str(opt.get("underlying") or "NIFTY").upper() not in ("NIFTY", "NIFTY 50"):
                    raise ValueError("This tool takes NIFTY 50 files only.")
            days = {parse_date(x["expiryDate"]) for x in (item, ce, pe) if x.get("expiryDate")}
            if not days and len(data.get("expiryDates", [])) == 1:
                days.add(parse_date(data["expiryDates"][0]))
            if len(days) != 1:
                raise ValueError("Each strike needs one unambiguous expiryDate.")
            row = Row(num(item["strikePrice"], required=True), nse_leg(ce), nse_leg(pe))
            groups.setdefault(days.pop(), []).append(row)
        for expiry, rows in groups.items():
            frames.append(
                make_frame(
                    expiry,
                    stamp,
                    data["underlyingValue"],
                    rows,
                    "demo" if doc.get("example") else "file",
                    "source",
                )
            )
    return frames


# Store source fields, then recompute derived columns on import.
FIELDS = (
    "oi",
    "pct",
    "ltp",
    "iv",
    "volume",
    "bid",
    "ask",
    "bid_qty",
    "ask_qty",
    "buy_qty",
    "sell_qty",
    "buy_orders",
    "sell_orders",
)
FLAT_FIELDS = ["symbol", "origin", "clock_kind", "timestamp", "expiry", "spot", "strike"] + [
    side + "_" + field for side in ("ce", "pe") for field in FIELDS
]


def csv_bytes(frames: Iterable[Frame]):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(FLAT_FIELDS + ["d_pct", "ce_oi_delta", "pe_oi_delta"])
    history = {}
    for frame in frames:
        old = previous_rows(frame, history.get(frame.expiry))
        for r in frame.rows:
            vals = [getattr(leg, field) for leg in (r.ce, r.pe) for field in FIELDS]
            writer.writerow(
                [
                    "NIFTY",
                    frame.origin,
                    frame.clock_kind,
                    frame.stamp.isoformat(),
                    frame.expiry.isoformat(),
                    frame.spot,
                    r.strike,
                ]
                + vals
                + [d_percent(r), delta(r, old.get(r.strike), "ce"), delta(r, old.get(r.strike), "pe")]
            )
        history[frame.expiry] = frame
    return buf.getvalue().encode("utf-8-sig")


def csv_grid(blob):
    return [
        line
        for line in csv.reader(io.StringIO(blob.decode("utf-8-sig")), strict=True)
        if any(x.strip() for x in line)
    ]


def is_wide(grid):
    return any(
        any(x.strip().lower() in ("strike", "strike price") for x in line)
        and sum(x.strip().lower() == "oi" for x in line) == 2
        for line in grid[:4]
    )


def read_flat(grid):
    names = [x.strip().lower() for x in grid[0]]
    if not {"timestamp", "expiry", "spot", "strike", "ce_oi", "pe_oi"} <= set(names):
        raise ValueError("Use the supplied flat CSV header or a calls / strike / puts CSV.")
    if len(set(names)) != len(names):
        raise ValueError("Duplicate column name in CSV.")
    groups = {}
    for line in grid[1:]:
        if len(line) != len(names):
            raise ValueError("CSV row length differs from the header. Quote numbers containing commas.")
        obj = dict(zip(names, line))
        if obj.get("symbol", "NIFTY").strip().upper() not in ("NIFTY", "NIFTY 50"):
            raise ValueError("Import only NIFTY 50 snapshots.")

        def leg(side, obj=obj):
            return Leg(*(num(obj.get(side + "_" + key), signed=key == "pct") for key in FIELDS))

        row = Row(num(obj["strike"], required=True), leg("ce"), leg("pe"))
        day, stamp = parse_date(obj["expiry"]), parse_time(obj["timestamp"])
        origin = "demo" if obj.get("origin") == "demo" else "file"
        kind = obj.get("clock_kind", "snapshot")
        if kind not in ("snapshot", "received", "source", "manual", "simulated"):
            kind = "snapshot"
        key = day, stamp, num(obj["spot"], required=True), origin, kind
        groups.setdefault(key, []).append(row)
    return [
        make_frame(day, stamp, spot, rows, origin, kind)
        for (day, stamp, spot, origin, kind), rows in groups.items()
    ]


def read_wide(grid, expiry, stamp, spot):
    """Calls and puts share field names. Locate columns relative to Strike."""

    def clean(s):
        return re.sub("[^a-z0-9]", "", s.lower())

    head = next(i for i, line in enumerate(grid[:4]) if is_wide([line]))
    titles = [clean(x) for x in grid[head]]
    mid = next(i for i, x in enumerate(titles) if x in ("strike", "strikeprice"))

    def fields(indices):
        return {titles[i]: i for i in indices if titles[i]}

    calls, puts = fields(range(mid)), fields(range(mid + 1, len(titles)))
    if any(not {"oi", "ltp"} <= set(f) for f in (calls, puts)):
        raise ValueError("Expected OI and LTP on each side of Strike.")
    rows = []
    for line in grid[head + 1 :]:
        if any(c.strip().lower() in ("total", "totals", "tot") for c in line):
            continue
        if len(line) < len(titles) and any(titles[len(line) :]):
            raise ValueError("Missing columns in wide CSV. Check delimiters and alignment.")
        if line[mid].strip() in ("", "-", "—"):
            continue

        def leg(cols, line=line):
            def get(*names, signed=False):
                return next((num(line[cols[k]], signed=signed) for k in names if k in cols), None)

            oi = get("oi")
            change = get("chnginoi", "changeinoi", "chgoi", "chngoi", signed=True)
            return Leg(
                oi,
                percent(oi, change=change),
                get("ltp"),
                get("iv"),
                get("volume", "vol"),
                get("bid", "bidprice"),
                get("ask", "askprice"),
                get("bidqty", "bidquantity"),
                get("askqty", "askquantity"),
            )

        rows.append(Row(num(line[mid], required=True), leg(calls), leg(puts)))
    return [make_frame(expiry, stamp, spot, rows, "file", "manual")]


def read_paste(text, expiry, stamp, spot):
    """The linked app's displayed 12-column body. Ignore its old deltas and D%."""
    rows = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        fields = line.split("\t") if "\t" in line else line.split()
        if len(fields) != 12:
            raise ValueError(
                "Paste the 12 data columns only, one strike per line. Leave out both header rows."
            )
        values = [num(x, signed=i in (2, 4, 6, 8, 11), required=i == 5) for i, x in enumerate(fields)]
        ivc, oc, pc, lc, _, k, _, lp, pp, op, ivp, check = values
        row = Row(k, Leg(oc, pc, lc, ivc), Leg(op, pp, lp, ivp))
        d = d_percent(row)
        if d is not None and check is not None and abs(d - check) > 0.02:
            raise ValueError("D% does not match these OI values. Check the pasted column order.")
        rows.append(row)
    return [make_frame(expiry, stamp, spot, rows, "file", "manual")]


def timeline(frames):
    if not frames:
        raise ValueError("The file contains no option chains.")
    indexed = {}
    for frame in frames:
        series = indexed.setdefault(frame.expiry, {})
        if frame.stamp.replace(microsecond=0) in series:
            raise ValueError("Conflicting snapshots at the same time. Check spot, source and expiry.")
        series[frame.stamp.replace(microsecond=0)] = frame
    if len({(f.origin, f.clock_kind) for f in frames}) > 1:
        raise ValueError("Keep one data source and time convention per upload.")
    return {day: [v[t] for t in sorted(v)] for day, v in sorted(indexed.items())}


CSS = """
.nc {
 --ink:#142c3e; --muted:#51667a; --line:#dfe7ed; --ce:#007d52; --pe:#c23345;
 --ces:#e5f6f0; --pes:#fdecf0; --paper:#fff; color:var(--ink);
 font:14px/1.4 'Segoe UI',Inter,Arial,sans-serif; font-variant-numeric:tabular-nums;
}
.nc * {box-sizing:border-box}
.nc .top, .nc .hline, .nc .meta, .nc .brand {display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.nc .top,.nc .hline {justify-content:space-between}
.nc .brand {font-size:25px;font-weight:700;letter-spacing:-.8px;line-height:1.25}
.nc .symbol {width:34px;height:34px;display:flex;justify-content:center;align-items:center;
 gap:3px;background:#10364a;border-radius:10px}
.nc .symbol i {width:4px;background:#59e3be;height:12px;transform:skew(-12deg);border-radius:1px}
.nc .symbol i:nth-child(2) {height:21px;background:#fff}
.nc .symbol i:nth-child(3) {height:16px}
.nc .meta,.nc .note {color:var(--muted);font-size:12px}
.nc .note {padding:9px 0 0;line-height:1.55}
.nc .flag {display:inline-flex;align-items:center;gap:6px;font-size:11px;letter-spacing:.6px;
 background:#e2f5ef;color:#006050;padding:5px 9px;border-radius:5px;font-weight:700}
.nc .demo {background:#fff0d0;color:#815300}
.nc .err {background:#ffe5e5;color:#921b1b}
.nc .flag:before {content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.nc .tiles {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:18px}
.nc .tile {border:1px solid var(--line);background:#fff;border-radius:12px;padding:14px 18px;min-width:0}
.nc .tile:first-child {background:#10364a;border-color:#10364a;color:white}
.nc .tile small,.nc .tiny {display:block;font-size:11px;font-weight:700;letter-spacing:.92px;text-transform:uppercase;color:var(--muted)}
.nc .tile strong {display:block;font-size:clamp(20px,2vw,29px);line-height:1.3;letter-spacing:-.8px;margin:5px 0 3px;overflow-wrap:anywhere}
.nc .tile span {display:block;color:var(--muted);font-size:12px}
.nc .tile:first-child small {color:#79e7ce}
.nc .tile:first-child span {color:#deeff4}
.nc .hline {margin:1px 0 10px;font-size:12px;color:var(--muted)}
.nc .hline b {font-weight:700;color:var(--ink)}
.nc .call, .nc .call b {color:var(--ce)}
.nc .put, .nc .put b {color:var(--pe)}
.nc .pair {display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.nc .pill {font-weight:600;font-size:12px}
.nc .pill:before {content:"";display:inline-block;width:8px;height:8px;background:currentColor;
 margin-right:6px;border-radius:2px}
.nc .well {border:1px solid var(--line);border-radius:12px;overflow:auto;max-height:73vh;
 background:#fff;scrollbar-width:thin;scrollbar-color:#bcccd7 #f4f7fa}
.nc table.grid {border:0;width:100%;border-collapse:separate;border-spacing:0;margin:0;
 font-size:13px;color:var(--ink);font-weight:500;white-space:nowrap;line-height:1.35}
.nc .grid th,.nc .grid td {padding:8px 9px;text-align:right;border:0;border-bottom:1px solid #e7edf2;
 vertical-align:middle;font-size:inherit;font-weight:inherit;line-height:inherit;color:inherit}
.nc table.grid thead {position:sticky;top:0;z-index:3}
.nc table.grid th {font-weight:600;color:#42596c;font-size:12px;background:#f7f9fb}
.nc table.grid .group th {text-transform:uppercase;font-weight:700;letter-spacing:1.25px;text-align:center;padding:9px 6px}
.nc table.grid .ce {background:var(--ces);color:var(--ce)}
.nc table.grid .pe {background:var(--pes);color:var(--pe)}
.nc table.grid .mid {background:#edf2f6;color:#1d3e54;font-weight:700;text-align:center}
.nc table.grid .bold {font-weight:700}
.nc .grid tbody tr:last-child td {border-bottom:0}
.nc .grid tbody tr:hover td {box-shadow:inset 0 0 0 100px #2468900a}
.nc .grid .atm {background:#fff6dd}
.nc .grid .atm td {border-top:1px solid #e6ba4b;border-bottom:1px solid #e6ba4b}
.nc .grid .atm .mid {background:#ffdf8d;color:#563900}
.nc .atm-tag {font-size:9px;margin-left:5px;letter-spacing:.4px}
.nc td.up {color:#006957;background:#eeF9f4}
.nc td.down {color:#ae3450;background:#fef0f3}
.nc .grid .dim {color:#8093a1}
.nc .grid .peak {font-weight:700;box-shadow:inset 0 -2px currentColor}
.nc .profile {height:8px;background:#eff3f7;border-radius:2px;overflow:hidden}
.nc .profile i {height:100%;display:block;border-radius:2px}
.nc .grid td.bar {width:26%;padding:0 10px}
.nc .split {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.nc .watch {color:inherit;font-weight:700;font-size:14px;padding-bottom:10px}
.nc .watch.call {color:var(--ce)} .nc .watch.put {color:var(--pe)}
.nc .watch span {font-size:12px;color:var(--muted);font-weight:400}
.nc .classic td,.nc .classic th {border-right:1px solid #ddd!important;padding:6px!important;font-size:12px!important}
.nc .classic .classic-atm {background:#ff4d4d}
.nc .classic tr .mid {background:#917d7d!important;color:#111!important}
.nc .classic .group th {background:white!important;text-transform:none!important;letter-spacing:0!important;color:#555!important}
@media(max-width:1100px) {
 .nc .tile {padding:12px}.nc table.grid {font-size:12px}
 .nc table.grid td,.nc table.grid th {padding:8px 6px}
}
@media(max-width:850px) {
 .nc .split {grid-template-columns:minmax(0,1fr)}
 .nc .tiles {grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}
 .nc .brand {font-size:22px}.nc .meta {gap:6px}.nc .tile span {font-size:11px}
 .nc .well {max-height:68vh}
 .nc .grid.compact {font-size:11px}
 .nc .grid.compact td,.nc .grid.compact th {padding:8px 4px;font-size:11px}
 .nc .compact .extra,.nc .compact .group,.nc .compact .atm-tag {display:none}
 .nc .compact .ce-ltp {color:var(--ce)}.nc .compact .pe-ltp {color:var(--pe)}
}
"""
APP_CSS = """
[data-testid="stMainBlockContainer"] {padding-top:3.8rem;padding-bottom:2rem;max-width:1720px}
section[data-testid="stSidebar"] {border-right:1px solid #e2e9ee}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top:1.1rem}
[data-testid="stSidebar"] label p {font-weight:550;font-size:13px;color:#384f61}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.88rem}
[data-testid="stMain"] [data-testid="stTabs"] button p {font-size:14px;font-weight:600}
@media(min-width:900px){[data-testid="stMainBlockContainer"] {padding-left:3.2vw;padding-right:3.2vw}}
@media(max-width:700px){[data-testid="stMainBlockContainer"] {padding:3.9rem .8rem 1rem}}
"""


def fmt(x, digits=0, signed=False):
    if x is None:
        return "—"
    return format(x, ("+" if signed and x != 0 else "") + ",." + str(digits) + "f")


def strike(k):
    return fmt(k, 0 if k % 1 == 0 else 2)


def amount(x):
    if x is None:
        return "—"
    if abs(x) >= 10000000:
        return fmt(x / 10000000, 2) + " Cr"
    if abs(x) >= 100000:
        return fmt(x / 100000, 2) + " L"
    return fmt(x)


def wrap(html):
    return '<div class="nc">' + html + "</div>"


def header(frame, atm, file_mode, error=False):
    demo_mode = frame.origin == "demo"
    label = "Sample data" if demo_mode else "Imported data" if file_mode else "NSE file"
    if error:
        label = "Check timestamp"
    tag = "err" if error else "demo" if demo_mode else ""
    clock_text = {
        "simulated": "Simulated",
        "received": "Received",
        "manual": "Entered",
        "source": "Source",
        "snapshot": "Snapshot",
    }[frame.clock_kind]
    time_str = label_date(frame.stamp) + " · " + frame.stamp.strftime("%H:%M:%S") + " IST"
    count, ce, pe = paired_totals(frame.rows)
    ratio_text = fmt(ratio(pe, ce), 3)
    premium = None if None in (atm.ce.ltp, atm.pe.ltp) else atm.ce.ltp + atm.pe.ltp
    atm_detail = f"CE {fmt(atm.ce.ltp, 2)}  ·  PE {fmt(atm.pe.ltp, 2)}"
    cards = [
        ("NIFTY 50 spot", fmt(frame.spot, 2), "Expiry  " + label_date(frame.expiry)),
        ("ATM strike", strike(atm.strike), f"Spot − strike   {fmt(frame.spot - atm.strike, 2, True)}"),
        ("ATM straddle", ("₹" if premium is not None else "") + fmt(premium, 2), atm_detail),
        ("OI put / call · PCR", ratio_text, f"{count} of {len(frame.rows)} strikes paired"),
    ]
    tiles = "".join(
        f"<div class='tile'><small>{a}</small><strong>{b}</strong><span>{c}</span></div>"
        for a, b, c in cards
    )
    return wrap(f"""
    <div class="top"><div class="brand"><div class="symbol"><i></i><i></i><i></i></div>NIFTY Flow</div>
    <div class="meta"><span class="flag {tag}">{label.upper()}</span>{clock_text} {time_str}</div></div>
    <div class="tiles">{tiles}</div>""")


def table(head, rows, style=""):
    return (
        f'<div class="well"><table class="grid {style}"><thead>'
        + head
        + "</thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def tint(x, classic=False, kind="change", high=False):
    if x is None:
        return ""
    if high and classic:
        return "background:#006400;color:#fff"
    if not x:
        return ""
    if classic:
        if kind == "d":
            return ("background:#f00" if x > 0 else "background:#006400") + ";color:white"
        if kind in ("ce", "pe"):
            return (
                "background:#006400" if (x > 0) == (kind == "ce") else "background:#8b0000"
            ) + ";color:white"
        power = int(min(abs(x) / 50, 1) * 255)
        bg = f"0,{power},0" if x > 0 else f"{power},0,0"
        return f"background:rgb({bg});color:" + ("black" if power > 150 else "white")
    v = -x if kind == "d" else x
    rgb, ink = ("0,142,104", "#00614e") if v > 0 else ("209,51,96", "#a32e50")
    strength = (
        0.07 + min(1, abs(v) / (100 if kind == "d" else 50)) * 0.13 if kind in ("d", "change") else 0.07
    )
    return f"background:rgba({rgb},{strength:.3f});color:{ink}"


def cell(text, cls="", style="", title=""):
    return f'<td class="{cls}" style="{style}" title="{escape(title, quote=True)}">{text}</td>'


def chain(frame, old, rows, atm, classic, radius):
    best = {s: peak(rows, s, classic) for s in ("ce", "pe")}
    maxval = {s: max((getattr(r, s).oi or 0 for r in rows), default=0) for s in ("ce", "pe")}
    details = []
    for side, label, cls in (("ce", "Call", "call"), ("pe", "Put", "put")):
        top = best[side]
        value = f"{strike(top.strike)} · {amount(getattr(top, side).oi)}" if top else "—"
        details.append(f'<span class="pill {cls}">{label} peak &nbsp;{value}</span>')
    suffix = f"±{radius:,} pts" if radius else "All strikes"
    bar = (
        f'<div class="hline"><div class="pair">{"".join(details)}</div>'
        f"<div><b>{len(rows)} strikes</b> &nbsp;·&nbsp; {suffix}</div></div>"
    )
    head = """<tr class="group"><th colspan="5" class="ce">Calls · CE</th>
    <th class="mid"></th><th colspan="5" class="pe">Puts · PE</th><th></th></tr>"""
    labels = {"iv": "IV", "oi": "OI", "pct": "OI Δ%", "ltp": "LTP", "step": "Δ OI"}
    ce_keys = ["iv", "oi", "pct", "ltp", "step"] if classic else ["iv", "oi", "pct", "step", "ltp"]
    pe_keys = list(reversed(ce_keys))

    def heads(keys, side):
        desc = {
            "step": "Current OI minus previous snapshot",
            "pct": "OI change from source baseline (%)",
        }

        def th(k):
            cls = "extra" if k in ("iv", "pct", "step") else side + "-" + k
            label = side.upper() + " LTP" if k == "ltp" else labels[k]
            return f'<th class="{cls}" title="{desc.get(k, "")}">{label}</th>'

        return "".join(map(th, keys))

    head += (
        "<tr>"
        + heads(ce_keys, "ce")
        + '<th class="mid">Strike</th>'
        + heads(pe_keys, "pe")
        + '<th title="100 × (CE OI − PE OI) / (CE OI + PE OI)">D%</th></tr>'
    )
    lookup = previous_rows(frame, old)
    lines = []
    for row in rows:

        def segment(side, keys, row=row):
            leg = getattr(row, side)
            change = delta(row, lookup.get(row.strike), side)
            cells = []
            for key in keys:
                val = change if key == "step" else getattr(leg, key)
                if key == "step" and classic and val is None and leg.oi is not None:
                    val = 0
                style, cls = "", ""
                if key in ("iv", "pct", "step"):
                    cls = "extra"
                if key == "oi":
                    high = row == best[side]
                    if classic:
                        style = tint(val, True, high=high) if high else ""
                    elif val and maxval[side]:
                        x = 100 * val / maxval[side]
                        color, direction, ink = (
                            ("#c7eee4", "left", "var(--ce)")
                            if side == "ce"
                            else ("#ffdadc", "right", "var(--pe)")
                        )
                        style = f"background:linear-gradient(to {direction},{color} {x:.2f}%,transparent {x:.2f}%)"
                        if high:
                            style += ";color:" + ink
                            cls = "peak"
                if key == "pct":
                    style = tint(val, classic)
                if key == "step":
                    style = tint(val, classic, side)
                if key == "ltp":
                    cls = side + "-ltp bold"
                digits = 2 if key in ("ltp", "iv", "pct") else (2 if val is not None and val % 1 else 0)
                cells.append(
                    cell(
                        fmt(val, digits, key in ("pct", "step")),
                        cls,
                        style,
                        f"{strike(row.strike)} {side.upper()} · {labels[key]}",
                    )
                )
            return "".join(cells)

        cls = ("classic-atm" if classic else "atm") if row == atm else ""
        tag = '<span class="atm-tag">ATM</span>' if row == atm and not classic else ""
        spread = d_percent(row)
        if classic and row.ce.oi == row.pe.oi == 0:
            spread = 0
        lines.append(
            f'<tr class="{cls}">'
            + segment("ce", ce_keys)
            + cell(strike(row.strike) + tag, "mid")
            + segment("pe", pe_keys)
            + cell(fmt(spread, 2, True), "bold", tint(spread, classic, "d"))
            + "</tr>"
        )
    if classic:
        note = "Classic peaks skip multiples of 500. Positive CE Δ OI is green. Positive PE Δ OI is red. The first reading shows zero."
    else:
        note = "Gold marks ATM. Bars compare OI within each side. OI Δ% uses the source baseline. Δ OI compares snapshots."
    note += " D% is positive when call OI exceeds put OI."
    if lookup:
        note += f" &nbsp; Previous snapshot · {old.stamp.strftime('%H:%M:%S')} IST."
    else:
        note += " No earlier snapshot."
    return wrap(
        bar + table(head, lines, "classic" if classic else "compact") + f'<div class="note">{note}</div>'
    )


def profile(rows, atm):
    scale = max((leg.oi or 0 for row in rows for leg in (row.ce, row.pe)), default=0) or 1
    total, calls, puts = paired_totals(rows)

    def bar(x, side):
        width = 100 * (x or 0) / scale
        position = "margin-left:auto;" if side == "ce" else ""
        return (
            f'<td class="bar"><div class="profile"><i style="{position}background:var(--{side});'
            f'width:{width:.2f}%"></i></div></td>'
        )

    def oi(x):
        return cell(fmt(x, 2 if x and x % 1 else 0))

    lines = []
    for row in rows:
        style = "atm" if row == atm else ""
        lines.append(
            f'<tr class="{style}">'
            + oi(row.ce.oi)
            + bar(row.ce.oi, "ce")
            + cell(strike(row.strike), "mid")
            + bar(row.pe.oi, "pe")
            + oi(row.pe.oi)
            + cell(fmt(ratio(row.pe.oi, row.ce.oi), 3))
            + "</tr>"
        )
    head = """<tr><th colspan="2" class="ce" style="text-align:left">Call OI</th>
            <th class="mid">Strike</th><th colspan="2" class="pe">Put OI</th><th>Put / Call</th></tr>"""
    return wrap(
        f"""<div class="hline"><div class="pair">
        <span class="pill call">Call OI &nbsp;{amount(calls) if total else "—"}</span>
        <span class="pill put">Put OI &nbsp;{amount(puts) if total else "—"}</span></div>
        <div>Window PCR &nbsp;<b>{fmt(ratio(puts, calls), 3)}</b> &nbsp;·&nbsp; {total} paired strikes</div></div>"""
        + table(head, lines)
        + '<div class="note">Both sides use the same scale. Totals use visible strikes with both OI values. The summary above uses the full file or response.</div>'
    )


def book(rows, atm):
    head = """<tr class="group"><th class="ce" colspan="4">Calls · CE</th><th></th>
        <th class="pe" colspan="4">Puts · PE</th></tr>
        <tr><th>Volume</th><th>Bid</th><th>Ask</th><th>Spread</th><th class="mid">Strike</th>
        <th>Spread</th><th>Bid</th><th>Ask</th><th>Volume</th></tr>"""

    def spread(leg):
        if not leg.bid or not leg.ask or leg.bid > leg.ask:
            return None
        return leg.ask - leg.bid

    result = []
    for row in rows:
        ce, pe = row.ce, row.pe
        style = "atm" if row == atm else ""
        result.append(
            f'<tr class="{style}">'
            + cell(fmt(ce.volume))
            + cell(fmt(ce.bid, 2))
            + cell(fmt(ce.ask, 2))
            + cell(fmt(spread(ce), 2), "bold")
            + cell(strike(row.strike), "mid")
            + cell(fmt(spread(pe), 2), "bold")
            + cell(fmt(pe.bid, 2))
            + cell(fmt(pe.ask, 2))
            + cell(fmt(pe.volume))
            + "</tr>"
        )
    return wrap(
        table(head, result)
        + '<div class="note">Spread = ask − bid. Missing, crossed or zero quotes have no displayed spread. Volume is cumulative as supplied.</div>'
    )


def watch(frame, targets):
    def panel(side, target):
        title = "Calls" if side == "ce" else "Puts"
        cls = "call" if side == "ce" else "put"
        head = "<tr><th>Strike</th><th>LTP</th><th>Gap ₹</th><th>Bid</th><th>Ask</th><th>OI</th></tr>"
        result = []
        for row in nearest(frame.rows, side, target):
            leg = getattr(row, side)
            result.append(
                "<tr>"
                + cell(strike(row.strike), "mid")
                + cell(fmt(leg.ltp, 2), "bold")
                + cell(fmt(leg.ltp - target, 2, True))
                + cell(fmt(leg.bid, 2))
                + cell(fmt(leg.ask, 2))
                + cell(amount(leg.oi))
                + "</tr>"
            )
        body = table(head, result) if result else "No positive last prices."
        return f'<div><div class="watch {cls}">{title} &nbsp; <span>Near ₹{fmt(target, 2)}</span></div>{body}</div>'

    return wrap(
        '<div class="split">' + panel("ce", targets[0]) + panel("pe", targets[1]) + "</div>"
        '<div class="note">Five nearest positive premiums per side from the full snapshot. Gap = last price − reference. This is a quote comparison only. It does not confirm a candle close or place orders.</div>'
    )


def html_report(panels, title, status):
    nav = "".join(f'<a href="#s{i}">{name}</a>' for i, (name, _) in enumerate(panels))
    blocks = "".join(
        f'<section id="s{i}"><h2>{name}</h2>{body}</section>' for i, (name, body) in enumerate(panels)
    )
    return (
        """<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
    <title>NIFTY Option Chain · Offline snapshot</title><style>"""
        + CSS
        + """
    html {scroll-behavior:smooth}body{background:#f4f7fa;margin:0;color:#143148;
    font:14px/1.4 'Segoe UI',Arial,sans-serif}
    main{max-width:1280px;margin:0 auto;padding:28px 3vw}
    nav{display:flex;gap:20px;flex-wrap:wrap;margin:22px 0 8px;padding:12px 0;border-block:1px solid #d9e3ec}
    nav a{font-weight:600;color:#005f58;text-decoration:none} nav a:hover{text-decoration:underline}
    section{padding:14px 0;scroll-margin-top:12px}h2{font-size:18px;letter-spacing:-.3px;margin:0 0 12px}
    footer,.status{font-size:12px;color:#4b6274;margin-top:12px}
    .nc .well{max-height:none}
    @media print{@page{size:A4 landscape;margin:10mm}body{background:white}
    main{padding:0}nav{display:none}.nc .well{overflow:visible}
    .nc table.grid{font-size:10px}.nc table.grid th,.nc table.grid td{padding:4px}
    .nc table.grid thead{position:static}section+section{break-before:page}
    *{print-color-adjust:exact;-webkit-print-color-adjust:exact}tr{break-inside:avoid}}
    </style></head><body><main>"""
        + title
        + '<div class="status">Offline snapshot · '
        + escape(status)
        + "</div><nav>"
        + nav
        + "</nav>"
        + blocks
        + "<footer>Fixed snapshot · No live updates or order execution. OI and volume use source units. L = lakh, Cr = crore. Prices in INR.</footer></main></body></html>"
    ).encode("utf-8")


# 4. Streamlit controls. Changes to layout never create phantom OI updates.
def flow_panel(data, archive=False):
    title = f"NIFTY_{data['day']}_{data['expiry']}"
    st.iframe(render(data), height="content", alt="NIFTY call and put flow history")
    with st.container(horizontal=True):
        st.download_button(
            "History CSV",
            history_csv(data),
            title + "_flow.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
        st.download_button(
            "Interactive snapshot",
            render(data, False).encode(),
            title + "_flow.html",
            "text/html",
            icon=":material/monitoring:",
            on_click="ignore",
        )
        st.download_button(
            "History JSON",
            payload_json(data).encode(),
            title + "_flow.json",
            "application/json",
            icon=":material/save_alt:",
            on_click="ignore",
        )
    if not archive:
        st.caption(
            "Flow covers the whole loaded expiry. The strike window changes only the detail tables."
        )


# 5. Private sessions. Only explicit uploads and an optional local folder.
LIMIT_ROWS = 160000
MAX_UNPACKED = 64 * 1024 * 1024
STAMPED = re.compile(
    r"(SAMPLE_)?NIFTY_(\d{4}-\d\d-\d\d)_(\d{6})_(\d{4}-\d\d-\d\d)_([0-9]+(?:\.[0-9]+)?)\.csv",
    re.IGNORECASE,
)
RECOGNIZED_ERRORS = (
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    AttributeError,
    UnicodeError,
    csv.Error,
    OSError,
    EOFError,
    OverflowError,
    zlib.error,
    RecursionError,
)


def file_metadata(name):
    m = STAMPED.fullmatch(name)
    if not m:
        return None
    fake, day, ts, exp, spot = m.groups()
    return (
        parse_date(exp),
        parse_time(day + " " + ts[:2] + ":" + ts[2:4] + ":" + ts[4:]),
        num(spot, required=True),
        bool(fake),
    )


def series_id(f):
    return (f.stamp.date().isoformat(), f.expiry.isoformat(), f.origin, f.clock_kind)


def session_label(sid):
    day, exp, origin, kind = sid
    return (
        f"{day} · expiry {exp} · "
        + ("sample " if origin == "demo" else "")
        + {
            "manual": "CSV",
            "source": "JSON",
            "simulated": "replay",
            "snapshot": "flat CSV",
            "received": "archive",
        }.get(kind, "archive")
    )


def merge_frames(existing, new):
    """Copy on write. Never partially commit a batch with conflicting readings."""
    merged = {k: dict(v) for k, v in existing.items()}
    count = 0
    for frame in new:
        sid = series_id(frame)
        table = merged.setdefault(sid, {})
        t = frame.stamp.strftime("%H:%M:%S")
        if t in table:
            # Streamlit redefines dataclasses when rerunning a module.
            if csv_bytes([table[t]]) != csv_bytes([frame]):
                raise ValueError(
                    "Two different snapshots have the same second. Verify time, spot and expiry before adding them."
                )
            continue
        table[t] = frame
        count += 1
    if sum(len(f.rows) for table in merged.values() for f in table.values()) > LIMIT_ROWS or any(
        len(v) > 10000 for v in merged.values()
    ):
        raise ValueError("Session capacity reached. Save your session before starting another one.")
    return merged, count


def archive_bytes(frames, multiplier):
    """A portable, compressed CSV, never an executable object."""
    if not frames or len({series_id(f) for f in frames}) != 1:
        raise ValueError("Choose one series to save.")
    prefix = f"NIFTY_FLOW_3,{multiplier or 0}\n".encode()
    raw = prefix + csv_bytes(frames)
    if len(raw) > MAX_UNPACKED:
        raise ValueError("Session exceeds the restore limit. Export a shorter series.")
    packed = gzip.compress(raw, compresslevel=3, mtime=0)
    if len(packed) > MAX_UPLOAD:
        raise ValueError("Archive is too large to restore in one upload.")
    return packed


def decode_file(name, blob, meta=None):
    if not blob or len(blob) > MAX_UPLOAD:
        raise ValueError("Choose a nonempty file up to 24 MB.")
    lower = name.lower()
    if lower.endswith(".csv") and re.search(
        r"(?:BANKNIFTY|FINNIFTY|MIDCPNIFTY|NIFTYNXT50|SENSEX)", name, re.IGNORECASE
    ):
        raise ValueError("Choose NIFTY 50 only. The filename identifies another index.")
    if lower.endswith(".gz"):
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
            raw = stream.read(MAX_UNPACKED + 1)
        if len(raw) > MAX_UNPACKED:
            raise ValueError("Archive exceeds 64 MB after unpacking.")
        header, _, csvdata = raw.partition(b"\n")
        check = re.fullmatch(rb"NIFTY_FLOW_3,(\d{1,6})", header)
        if not check or int(check[1]) > 100000:
            raise ValueError("Choose a session saved by NIFTY Flow.")
        frames = read_flat(csv_grid(csvdata))
        if len({series_id(f) for f in frames}) != 1:
            raise ValueError("Invalid session contents.")
        return frames, int(check[1]) or None
    if lower.endswith(".json"):
        return read_nse(blob), None
    if not lower.endswith(".csv"):
        raise ValueError("Expected CSV, JSON or a saved session.")
    grid = csv_grid(blob)
    if not grid:
        raise ValueError("Empty CSV.")
    if not is_wide(grid):
        return read_flat(grid), None
    props = meta or file_metadata(name)
    if not props:
        raise ValueError("Enter spot, expiry and timestamp for the wide CSV.")
    expiry, stamp, spot, demo_file = props
    if not stamp or not expiry or not spot:
        raise ValueError("Each wide file requires a time, expiry and spot.")
    frames = read_wide(grid, expiry, stamp, spot)
    if demo_file:
        frames = [replace(f, origin="demo") for f in frames]
    return frames, 1 if demo_file else None


def add_batch(state, batch):
    incoming = []
    scales = dict(state.get("scales", {}))
    for name, blob, meta in batch:
        items, multiplier = decode_file(name, blob, meta)
        if not items:
            raise ValueError("The file has no option rows.")
        if multiplier:
            for sid in {series_id(f) for f in items}:
                if scales.get(sid) not in (None, multiplier):
                    raise ValueError(
                        "Conflicting units for an existing session. Check the correct lot size."
                    )
                scales[sid] = multiplier
        incoming.extend(items)
    if not incoming:
        raise ValueError("Select a file to add.")
    merged, count = merge_frames(state.get("chains", {}), incoming)
    active = series_id(max(incoming, key=lambda f: f.stamp))
    state.update(chains=merged, scales=scales, active=active)
    return count


def scan_folder(state, folder):
    """Process local files once per successful revision. No network access."""
    folder = Path(folder)
    if not folder.is_dir() or folder.is_symlink():
        return 0, 1
    seen = state.setdefault("seen", {})
    added = errors = 0
    for item in sorted(folder.iterdir()):
        if item.is_symlink() or not item.is_file() or item.suffix.lower() not in (".csv", ".json"):
            continue
        try:
            stat = item.stat()
            mark = (stat.st_size, stat.st_mtime_ns)
            if mark == seen.get(item.name):
                continue
            if stat.st_size > MAX_UPLOAD:
                raise ValueError
            content = item.read_bytes()
            # A writer should atomically rename completed readings into the folder.
            if len(content) != stat.st_size or item.stat().st_mtime_ns != stat.st_mtime_ns:
                continue
            added += add_batch(state, [(item.name, content, None)])
            seen[item.name] = mark
        except RECOGNIZED_ERRORS:
            errors += 1
    return added, errors


def add_controls(state):
    version = state.get("version", 0)
    files = st.file_uploader(
        "Add snapshots or restore session",
        type=["csv", "json", "gz"],
        accept_multiple_files=True,
        key=f"files_{version}",
        help="Select NIFTY 50 option-chain CSV files, records JSON, a flat CSV or a saved .gz session. Up to 24 MB per batch.",
    )
    if not files:
        return
    if sum(f.size for f in files) > MAX_UPLOAD:
        st.warning("The upload must be at most 24 MB in total.")
        return
    try:
        pending = []
        for i, f in enumerate(files):
            b = f.getvalue()
            if f.name.lower().endswith(".csv") and is_wide(csv_grid(b)):
                info = file_metadata(f.name)
                if not info:
                    pending.append(i)
        with st.form(f"submit_{version}"):
            meta = {}
            if pending:
                st.caption(
                    "Confirm these files cover one NIFTY 50 expiry. Use the spot and IST time from each snapshot."
                )
                prev = state.get("active")
                expiry = st.date_input(
                    "CSV expiry",
                    value=date.fromisoformat(prev[1]) if prev else None,
                    format="DD/MM/YYYY",
                )
                day = st.date_input("Trading date", value=now_ist().date(), format="DD/MM/YYYY")
                for i in pending:
                    st.text(files[i].name[:105])
                    ts = st.text_input(
                        f"IST time {i + 1}", placeholder="HH:MM:SS", key=f"ts_{version}_{i}"
                    )
                    spot = st.number_input(
                        f"NIFTY spot {i + 1}",
                        min_value=0.01,
                        value=None,
                        step=0.05,
                        format="%.2f",
                        key=f"spot_{version}_{i}",
                    )
                    meta[i] = expiry, day, ts, spot
                confirm = st.checkbox("These are NIFTY 50 files for the selected date and expiry.")
            submitted = st.form_submit_button("Add to session", type="primary", width="stretch")
        if not submitted:
            return
        if pending and not confirm:
            raise ValueError("Please confirm the NIFTY 50 chain and expiry.")
        raw = []
        for i, f in enumerate(files):
            props = None
            if i in meta:
                expiry, day, ts, spot = meta[i]
                if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?", ts.strip()):
                    raise ValueError("Use IST time in HH:MM:SS format.")
                props = (expiry, parse_time(str(day) + " " + ts.strip()), spot, False)
            raw.append((f.name, f.getvalue(), props))
        added = add_batch(state, raw)
        state.update(
            version=version + 1,
            notice=f"Added {added} reading(s)." if added else "Duplicate readings skipped.",
        )
        st.rerun()
    except RECOGNIZED_ERRORS as err:
        st.error(
            str(err)
            if type(err) is ValueError
            else "Could not read that file. Check the NSE fields and saved format. Existing history is unchanged."
        )


def unit_controls(state, sid):
    if sid[2] == "demo":
        return 1
    prior = state["scales"].get(sid)
    suffix = "_".join(sid)
    option = st.selectbox(
        "Volume and OI units",
        ["Choose units", "Individual units", "Contracts"],
        index=0 if not prior else 1 if prior == 1 else 2,
        key="scale_" + suffix,
    )
    mult = None
    if option == "Contracts":
        mult = st.number_input(
            "Units per contract",
            min_value=1,
            max_value=100000,
            value=prior if prior and prior > 1 else None,
            key="lot_" + suffix,
        )
    elif option == "Individual units":
        mult = 1
    state["scales"][sid] = mult
    return mult


def streamlit_main():
    st.set_page_config(
        page_title="NIFTY Flow · NSE", page_icon=":material/candlestick_chart:", layout="wide"
    )
    st.html("<style>" + CSS + APP_CSS + "</style>")
    state = st.session_state.setdefault("nse_workspace", {"chains": {}, "scales": {}, "version": 0})
    local = os.getenv("NIFTY_LOCAL_INBOX", "") == "1"
    with st.sidebar:
        st.html(wrap('<div class="tiny">Workspace &nbsp; / &nbsp; NIFTY 50</div>'))
        source = st.selectbox("Data source", ["NSE snapshots", "Sample replay"])
        imported = source == "NSE snapshots"
        if imported:
            st.link_button(
                "Open NSE option chain", "https://www.nseindia.com/option-chain", width="stretch"
            )
            st.caption("NIFTY 50 only · Upload authorized files here. No live website connection.")
            add_controls(state)
            if local:
                watching = st.toggle("Check local folder every 30s", value=True)
                if watching:

                    @st.fragment(run_every=30)
                    def monitor():
                        try:
                            count, failed = scan_folder(state, Path(__file__).parent / "private_inbox")
                        except OSError:
                            st.warning("Check that private_inbox is readable.")
                            return
                        if count:
                            state["notice"] = f"Loaded {count} new reading(s) from private_inbox."
                            st.rerun()
                        st.caption(f"Local folder checked at {now_ist():%H:%M:%S} IST.")
                        if failed:
                            st.warning(
                                "Check private_inbox and its file names. Incomplete or conflicting files were skipped."
                            )

                    monitor()
            if state.get("notice"):
                st.success(state.pop("notice"))
            empty = not state["chains"]
            if not empty:
                options = sorted(state["chains"], reverse=True)
                current = state.get("active", options[0])
                active = st.selectbox(
                    "Session and expiry",
                    options,
                    index=options.index(current),
                    format_func=session_label,
                    key=f"session_{state['version']}_{current}",
                )
                entries = state["chains"][active]
                frames = [entries[t] for t in sorted(entries)]
                expiry = frames[0].expiry
                multiplier = unit_controls(state, active)
                stamp = active[0] + "_" + active[1]
                st.caption(
                    f"{len(frames)} readings · {frames[0].stamp:%H:%M:%S} to {frames[-1].stamp:%H:%M:%S} IST"
                )
                try:
                    st.download_button(
                        "Save session",
                        archive_bytes(frames, multiplier),
                        f"NIFTY_{stamp}.csv.gz",
                        "application/gzip",
                        icon=":material/save_alt:",
                        width="stretch",
                        on_click="ignore",
                    )
                except ValueError as e:
                    st.warning(str(e))
                st.caption(
                    "Save the selected session before reloading or closing the tab. Reopen the .gz file above to continue."
                )
                with st.expander("Manage this session"):
                    proceed = st.checkbox(
                        "I have saved any readings I need", key=f"remove_confirm_{active}"
                    )
                    if st.button(
                        "Remove selected session", disabled=not proceed, key=f"remove_button_{active}"
                    ):
                        state["chains"].pop(active)
                        state["scales"].pop(active, None)
                        state.pop("active", None)
                        state["version"] += 1
                        st.rerun()
        else:
            empty = False
            expiry = st.selectbox("Expiry date", DEMO_EXPIRIES, format_func=label_date)
            frames = [demo(expiry, i) for i in range(len(DEMO_SPOTS))]
            multiplier = 1
            st.caption("All sample readings are fictional.")
    if empty:
        st.html(
            wrap("""<div class="top"><div class="brand"><div class="symbol"><i></i><i></i><i></i></div>NIFTY Flow</div>
        <span class="flag demo">AWAITING NSE FILES</span></div>""")
        )
        st.subheader("Start with your NIFTY option chain")
        st.markdown("""1. Select **NIFTY** and one expiry on the NSE option-chain page. Keep the matching spot and exchange time with your CSV.
2. Add one or more files in the sidebar. Confirm the date, expiry, IST time and spot for each wide CSV.
3. Choose the volume and OI units. If the file uses contracts, enter the lot size for that expiry.
4. Add a later reading to compare CE and PE. Choose **Save session** before closing this tab.""")
        st.info(
            "Only the files you add provide market readings. Choose Sample replay in the sidebar to explore the chart with fictional data."
        )
        return
    with st.sidebar:
        if len(frames) > 1:
            step = st.select_slider(
                "Snapshot · IST",
                options=list(range(len(frames))),
                value=len(frames) - 1,
                format_func=lambda i: frames[i].stamp.strftime("%H:%M:%S"),
                key=f"snap_{series_id(frames[-1])}_{len(frames)}",
            )
        else:
            step = 0
        radius = st.selectbox(
            "Strike window",
            WINDOWS,
            index=WINDOWS.index(DEFAULT_RANGE),
            format_func=lambda v: f"Spot ± {v:,} pts" if v else "All strikes",
        )
        style = st.segmented_control(
            "Table style", ["Enhanced", "Classic"], default="Enhanced", required=True, width="stretch"
        )
        with st.expander("Premium references", icon=":material/tune:"):
            call = st.number_input(
                "Call reference (₹)", min_value=0.05, value=DEFAULT_CE, step=1.0, format="%.2f"
            )
            put = st.number_input(
                "Put reference (₹)", min_value=0.05, value=DEFAULT_PE, step=1.0, format="%.2f"
            )

    frame = frames[step]
    previous = frames[step - 1] if step else None
    try:
        rows, atm = scope(frame, radius)
    except ValueError as err:
        st.warning(str(err))
        return
    title = header(frame, atm, imported)
    st.html(title)
    if frame.origin == "demo":
        status = "Fictional replay for testing."
        label = "Fictional replay"
    else:
        status = "File snapshot · No automatic website feed. Spot, time and expiry for wide CSVs come from your entries."
        label = "NSE snapshots"
        if frame.stamp > now_ist() + timedelta(minutes=2):
            st.warning("This time is in the future. Verify the date and IST timestamp.")
    st.caption(status)
    points = replay(frames[: step + 1])
    packed = pack(points, frame.stamp.date(), expiry, label, multiplier)
    panels = [
        ("Option chain", chain(frame, previous, rows, atm, style == "Classic", radius)),
        ("OI profile", profile(rows, atm)),
        ("Volume & spreads", book(rows, atm)),
        ("Premium finder", watch(frame, (call, put))),
    ]
    tabs = st.tabs(["CE vs PE"] + [p[0] for p in panels])
    with tabs[0]:
        if not multiplier:
            st.info("Choose volume and OI units in the sidebar to enable rupee estimates.")
        if len(points) == 1:
            st.info(
                "Baseline saved. Add a later reading for the same date and expiry to calculate turnover and OI changes."
            )
        if not any(p["buy"][2] or p["sell"][2] for p in points):
            st.caption(
                "Only best bid and ask sizes are available when the file omits full buy and sell quantities. No individual trader counts are supplied."
            )
        flow_panel(packed)
    for tab, (_, body) in zip(tabs[1:], panels):
        with tab:
            st.html(body)
    tag = "SAMPLE" if frame.origin == "demo" else "NIFTY"
    fname = f"{tag}_{frame.expiry}_{frame.stamp:%Y%m%d_%H%M%S}"
    report = html_report(panels, title, status)
    pair = ([previous] if previous_rows(frame, previous) else []) + [frame]
    with st.container(horizontal=True):
        st.download_button(
            "Full chain CSV",
            csv_bytes([frame]),
            fname + ".csv",
            "text/csv",
            on_click="ignore",
            icon=":material/download:",
        )
        if len(pair) > 1:
            st.download_button(
                "Compare two snapshots",
                csv_bytes(pair),
                fname + "_pair.csv",
                "text/csv",
                on_click="ignore",
                icon=":material/compare_arrows:",
            )
        st.download_button(
            "Chain report",
            report,
            fname + ".html",
            "text/html",
            on_click="ignore",
            icon=":material/description:",
        )
    with st.expander("How to read the numbers"):
        st.markdown("""
- **IV** is the provider's implied volatility. **LTP** is the last traded premium in rupees.
- **OI** is open interest in source units. **OI Δ%** uses the provider's reference OI. **Δ OI** uses consecutive snapshots of the same expiry, strike and calendar day.
- **D%** = 100 × (call OI − put OI) / (call OI + put OI). Red indicates more call OI, green more put OI.
- **PCR** is summed put OI divided by summed call OI. Only strikes with both OI values count. **ATM straddle** adds call and put LTP at the strike nearest spot.
- **L** means lakh and **Cr** means crore. A dash means unavailable. The enhanced table hides IV and change columns on narrow screens. Classic can scroll sideways.
- Full CSV keeps all strikes at one time. Save the session to reopen all of its readings. The report preserves the selected window and filters.
- All views are read-only. Premium proximity and OI colours are descriptive and do not confirm any trading signal.
""")


if __name__ == "__main__":
    streamlit_main()
