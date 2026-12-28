'use strict';
const D=window.PICTOR, M=D.models, names=['Base','自训 SFT','官方 SFT','官方 GRPO'];
const name=m=>names[M.indexOf(m)], el=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const num=(x,n=2)=>(+x).toFixed(n).replace('-','−');
const signed=x=>(+x>0?'+':'')+num(x);
const fmt=x=>Math.round(+x).toLocaleString('en-US');
const skill={count:'数量',object:'物体',attribute:'属性',position:'空间位置',verb:'动作'};
const table=(head,rows,css='')=>'<div class="scroll"><table class="'+css+'"><thead><tr>'+head.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const choose=(id,fn)=>{
 const btns=[...el(id).querySelectorAll('button')];
 btns.forEach(b=>b.onclick=()=>{btns.forEach(z=>z.setAttribute('aria-pressed',String(z===b)));fn(b.value)});
 fn(btns.find(b=>b.getAttribute('aria-pressed')==='true').value);
};
const byId=new Map(D.geneval2.map(r=>[r.case,r]));
const gallery=new Map(D.gallery.map((r,i)=>[r.case,i]));
let index=7;
function modal(title,html){
 el('dialog-title').textContent=title;
 el('dialog-body').innerHTML=html;
 el('popup').showModal(); el('popup').scrollTop=0;
}
el('close').onclick=()=>el('popup').close();
el('popup').onclick=e=>{if(e.target===el('popup')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}};
const src=(row,m)=>'images/'+m+'-'+row.case+'.png';
const prob=x=>num(x,x<0.1?4:2);
function questions(row){
 return table(['问题','预期','能力',...names],row.vqa_list.map(([q,a],j)=>[esc(q),esc(a),skill[row.skills[j]],...M.map(m=>row.models[m].atoms?prob(row.models[m].atoms[j]):'缺图')]),'qtable')+
 '<p class="note">预期答案对应的裁判软分已乘以 100。原子数表示提示的组合复杂度，实际问答数可能更多。</p>';
}
const samples={
 1:'官方 SFT 的数量和木质属性软分都超过 97，但“有没有狗”只得 0.0123。几何平均会放大这类裁判内部不一致的影响。',
 3:'Base 在卡车的闪光属性上得分接近 100，但“四只狗”一项仅得 0.33，拉低了整题得分。',
 7:'自训 SFT 在这一题得分最高。官方 GRPO 对火烈鸟存在性的判断接近零，拉低了整题 GM。',
 9:'自训 SFT 与官方 SFT 的差距集中在四只狮子的数量和互动关系。Base 在这道题发生代码错误。',
 15:'官方 GRPO 在此题接近满分。官方 SFT 在猪的数量和猴子与猪的位置关系上失分较多。'
};
function drawSample(){
 const row=D.gallery[index], g=byId.get(row.case);
 el('benchmark').textContent=row.case.slice(0,-3);
 el('seed').textContent='seed '+row.seed;
 el('prompt').textContent=row.prompt;
 el('prompt').classList.toggle('long',row.prompt.length>95);
 el('ordinal').textContent=(index+1).toString().padStart(2,'0')+' / 30';
 el('images').innerHTML=M.map((m,i)=>{
  const r=row.models[m],a=g?.models[m];
  const pic=r.image_sha256?'<button data-img="'+m+'" aria-label="放大'+name(m)+'的图片"><img alt="'+name(m)+' · '+esc(row.prompt)+'" width="512" height="512" src="'+src(row,m)+'"></button>':'<div class="failure">'+(r.status==='timeout'?'渲染超时':'代码错误')+'<br>未出图</div>';
  return '<figure>'+pic+'<figcaption><div class="row"><span class="model">'+names[i]+'</span>'+(g?'<span class="gm">GM '+num(a.gm)+'</span>':'')+'</div><small>'+(g?'AM '+num(a.am)+'　·　':'')+fmt(r.tokens)+' tokens'+(r.status==='blank'?' · 低方差':'')+'</small></figcaption></figure>';
 }).join('');
 el('caption').textContent=g?(samples[index]||'图下为同一提示的单题分数和输出长度。点击图片可放大查看原图。'):'PRISM 评分尚未完成。这里只展示图片和生成长度，不能据此比较四模型的整体审美水平。';
 el('atoms').hidden=!g;
 el('vqa').innerHTML=g?questions(g):'';
 el('hashes').innerHTML=table(['模型','原始 PNG','程序 SHA-256','程序原文'],M.map(m=>{
  const r=row.models[m];
  return [name(m),r.image_sha256?'<a href="'+src(row,m)+'" download>下载 ↓</a>':'缺图','<code>'+esc(r.program_sha256)+'</code>',r.program?'<a href="'+esc(r.program)+'" download>下载文本 ↓</a>':'未提供'];
 }));
}
function navigate(i){
 index=(i+D.gallery.length)%D.gallery.length;
 history.replaceState(null,'','#sample-'+D.gallery[index].case);
 drawSample();
}
el('images').onclick=e=>{
 const m=e.target.closest('[data-img]')?.dataset.img;
 if(!m)return;
 const row=D.gallery[index];
 modal(name(m)+' · '+row.case,'<img class="full" alt="'+esc(row.prompt)+'" src="'+src(row,m)+'"><div class="row"><small>512 × 512 · 原始 PNG</small><a href="'+src(row,m)+'" download>下载原图 ↓</a></div><p>'+esc(row.prompt)+'</p>');
};
el('prev').onclick=()=>navigate(index-1);
el('next').onclick=()=>navigate(index+1);
el('open-grid').onclick=()=>{
 const groups=['geneval2','prism'].map((ds,j)=>'<h3>'+(j?'PRISM · 14 题':'GenEval2 · 16 题')+'</h3><div class="contact">'+D.gallery.map((row,i)=>{
  if(row.benchmark!==ds)return '';
  const model=[M[1],M[2],M[3],M[0]].find(m=>row.models[m].image_sha256);
  return '<button data-index="'+i+'" aria-label="'+esc(row.case+' '+row.prompt)+'" class="'+(index===i?'active':'')+'"><img src="'+src(row,model)+'" alt="" loading="lazy">'+(i+1)+'. '+esc(row.case.slice(ds.length+1,-3))+'</button>';
 }).join('')+'</div>');
 modal('全部同题样例','<p class="note">按原始清单每 50 题选取一题。缩略图优先显示自训 SFT，有缺图时取其他模型。</p>'+groups.join('<br>'));
};
el('dialog-body').onclick=e=>{
 const b=e.target.closest('[data-index]');
 if(b){el('popup').close();navigate(+b.dataset.index);el('gallery').scrollIntoView()}
};
function linked(){
 const k=location.hash.replace(/^#sample-/,'');
 if(gallery.has(k)){index=gallery.get(k);el('gallery').scrollIntoView()}
 drawSample();
}
window.addEventListener('hashchange',linked);
linked();

function summary(mode){
 const all=mode==='all', prefix=all?'':'rendered_';
 el('summary').innerHTML=table(['模型','GenEval2 GM','AM','有图 / 800','DPG','DPG 有效率','GenEval2 平均 token'],D.metrics.map((r,i)=>{
  const g=D.render.find(a=>a.model===r.model&&a.dataset==='geneval2');
  return [names[i],num(r[prefix+'GM']),num(r[prefix+'AM']),g.images+' · '+num(r.valid_pct,3)+'%',num(r[prefix+'DPG']),num(r.DPG_valid_pct)+'%',fmt(g.mean_tokens)];
 }));
 el('summary-note').textContent=(all?'GenEval2 全部 800 题计分，缺图记零，低方差图保留。DPG 单图协议计 1,064 题。':'每组独立保留有图且可计分的题。DPG 四组计分数依次为 865、1,018、1,030、1,021，组间题目不同。')+' 出图率、有效率和平均生成长度始终按全部尝试统计。';
}
choose('denominator',summary);
el('refs').innerHTML=table(['发布模型','参考 GM','同批 GM','差值','参考 AM','同批 AM','差值'],[[0,31.5,60.2],[2,43.9,73.4],[3,49.5,77.4]].map(([i,gm,am])=>{
 const m=D.metrics[i];return[names[i],gm,num(m.GM),signed(m.GM-gm),am,num(m.AM),signed(m.AM-am)];
}));
const pos=x=>100*(Number(x)+5)/23+'%';
function intervals(){
 const mode=el('joint').querySelector('[aria-pressed=true]').value;
 const rows=D.paired_ci.filter(x=>x.mode===mode&&x.metric===el('metric').value);
 el('forest').innerHTML=rows.map(x=>'<div class="cirow"><div class="row"><span>'+name(x.target)+' − '+name(x.reference)+' <small>n='+x.n+'</small></span><span><b>'+signed(x.delta)+'</b> <small>['+num(x.lo95)+', '+num(x.hi95)+']</small></span></div><div class="track" style="color:var(--'+(+x.lo95>0?'teal':'gray')+')"><i style="left:'+pos(x.lo95)+';width:'+100*(x.hi95-x.lo95)/23+'%"></i><b style="left:'+pos(x.delta)+'"></b></div></div>').join('')+
 '<div class="axis">'+[-4,0,5,10,15].map(k=>'<span style="left:'+pos(k)+'">'+k+'</span>').join('')+'</div>';
}
choose('joint',intervals);el('metric').onchange=intervals;
function decomposition(){
 const k=el('source-metric').value;
 const rows=D.decomposition.filter(x=>x.metric===k&&[M[1],M[3]].includes(x.target)&&!(x.target===M[1]&&x.reference===M[2]));
 el('split').innerHTML=rows.map(r=>{
  const fraction=100*r.shared_contrib/(+r.shared_contrib+Math.abs(r.one_sided_net));
  return '<div class="breakdown"><div class="row"><b>'+name(r.target)+' − '+name(r.reference)+'</b><b>'+signed(r.delta)+'</b></div><div class="bar"><i style="width:'+fraction+'%"></i><b class="'+(+r.one_sided_net<0?'neg':'')+'" style="width:'+(100-fraction)+'%"></b></div><div class="row"><small>共同有图（'+r.both+' 题） '+signed(r.shared_contrib)+'</small><small>单方净贡献 '+signed(r.one_sided_net)+'</small></div></div>';
 }).join('')+'<div class="note">条长按两项贡献的绝对值归一化，斜线表示负贡献。</div>';
 el('reason').textContent=k==='GM'?'自训 SFT 的改善约 63% 来自共同出图的题。官方 GRPO 比官方 SFT 仅多出一张图，共同出图题贡献了约 96% 的净提升。':'自训 SFT 的提升约 65% 来自单方出图题。官方 GRPO 在共同出图题上有改善，但单方出图的净贡献为负，总分差的区间跨零。';
}
el('source-metric').onchange=decomposition;decomposition();
function group(mode){
 const list=mode==='count'?D.count_by_target:D.skills.filter(x=>mode==='skills'?x.metric in skill:x.metric.startsWith('GM_'));
 const raw=list.filter(x=>x.model===M[0]);
 el('skills').innerHTML=table([mode==='skills'?'能力':mode==='atoms'?'原子数':'目标个数',mode==='atoms'?'题数':'问答数',...names,'自训 − Base','GRPO − 官方 SFT'],raw.map(r=>{
  const rows=list.filter(x=>x.metric===r.metric&&x.expected_count===r.expected_count);
  const vals=M.map(m=>+rows.find(x=>x.model===m).score);
  return [r.expected_count||skill[r.metric]||r.metric.slice(3),r.denominator||r.n,...vals.map(x=>num(x)),signed(vals[1]-vals[0]),signed(vals[3]-vals[2])];
 }));
 el('skill-note').textContent={skills:'按相关问答取平均。自训 SFT 的数量分提高 12.81。官方 GRPO 的物体与数量提升较明确。动作只涉及 82 题，差值区间为 [−2.28, 15.96]。',count:'按数量问答的预期答案分组。要求六七个物体的题仍然较难，不同组的场景和物体也有差异。',atoms:'按提示清单中的原子数分组，每组 100 题，报告整题 GM。细分结果未做多重比较校正。'}[mode];
}
choose('skill-toggle',group);
el('reliability').innerHTML=table(['基准','模型','题数','有图','代码错误','超时','低方差','截断','平均 token'],['geneval2','dpg','prism','wise'].flatMap(k=>D.render.filter(r=>r.dataset===k).map(r=>[k==='geneval2'?'GenEval2':k.toUpperCase(),name(r.model),r.n,r.images,r.code_error,r.timeout,r.low_variance,r.truncated,fmt(r.mean_tokens)])));

const picIcon='<svg width="16" height="16" viewBox="0 0 18 18" aria-label="有图" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M2 5h3l1-2h6l1 2h3v10H2z"/><circle cx="9" cy="10" r="3"/></svg>';
const comparisons=D.geneval2.map(row=>{
 const v=M.map(m=>row.models[m]);
 return {row,vals:v,gap:v[1].gm-v[2].gm,grpo:v[3].gm-v[2].gm,both:!!(v[1].atoms&&v[2].atoms)};
});
let offset=0;
const limit=10;
function cases(){
 const q=el('query').value.trim().toLowerCase();
 const mode=el('subset').value;
 const score={gap:a=>Math.abs(a.gap),better:a=>a.gap,worse:a=>-a.gap,grpo:a=>a.grpo,decline:a=>-a.grpo,id:a=>-a.row.seed}[el('order').value];
 const list=comparisons.filter(a=>{
  if(!(a.row.case+' '+a.row.prompt).toLowerCase().includes(q))return false;
  if(mode==='large')return a.both&&Math.abs(a.gap)>50;
  if(mode==='sample')return gallery.has(a.row.case);
  if(mode==='fail')return a.vals.some(v=>!v.atoms);
  if(mode==='verb')return a.row.skills.includes('verb');
  return true;
 }).sort((a,b)=>score(b)-score(a));
 const rows=list.slice(offset,offset+limit);
 const delta=x=>'<span class="'+(x>0?'good':x<0?'warn':'')+'">'+signed(x)+'</span>';
 el('case-list').innerHTML=table(['题号','提示词 · GM',...names,'自训 − 官方 SFT','GRPO − 官方 SFT'],rows.map(a=>[
  '<button data-case="'+a.row.case+'">'+a.row.case.slice(9,13)+(gallery.has(a.row.case)?picIcon:'')+'</button>',
  esc(a.row.prompt),...a.vals.map(r=>r.atoms?num(r.gm):'<span class="warn">0 · 缺图</span>'),delta(a.gap),delta(a.grpo)
 ]),'case-table');
 el('found').textContent=list.length?'第 '+(offset+1)+'–'+(offset+rows.length)+' 题，共 '+list.length+' 题':'未找到匹配题目';
 el('back').disabled=offset===0;el('forward').disabled=offset+limit>=list.length;
}
el('case-list').onclick=e=>{
 const k=e.target.closest('button')?.dataset.case;
 if(!k)return;
 const r=byId.get(k);
 const view=gallery.has(k)?'<button class="primary" data-index="'+gallery.get(k)+'">看同题图 ↑</button>':'<small>轻量包未包含此题图片</small>';
 modal(k+' · '+r.atom_count+' 个原子','<p>'+esc(r.prompt)+'</p><div class="actions">'+view+'<small>seed '+r.seed+'</small></div>'+
 table(['模型','GM','AM','输出 token','状态'],M.map(m=>[name(m),num(r.models[m].gm),num(r.models[m].am),fmt(r.models[m].tokens),r.models[m].status]))+questions(r));
};
el('query').oninput=el('subset').onchange=el('order').onchange=()=>{offset=0;cases()};
el('back').onclick=()=>{offset-=limit;cases();el('cases').scrollIntoView()};
el('forward').onclick=()=>{offset+=limit;cases();el('cases').scrollIntoView()};
cases();

const svg=el('curve'), step=el('step');
function plot(){
 const key=el('series').value;
 const W=svg.clientWidth;
 if(!W)return;
 const H=svg.clientHeight,L=key==='learning_rate'?69:48,R=W-20,B=H-32,T=15;
 const x=s=>L+(R-L)*(s/2200);
 const nums=D.training.map(r=>r[key]===''?null:+r[key]);
 const clean=nums.filter(v=>v!==null);
 const lo=Math.min(...clean),hi=Math.max(...clean),pad=(hi-lo)*.045;
 const bottom=Math.max(0,lo-pad),top=hi+pad;
 const y=n=>T+(B-T)*(top-n)/(top-bottom);
 const average=nums.map((v,i)=>{
  if(i<9)return null;
  const arr=nums.slice(i-9,i+1);
  return arr.includes(null)?null:arr.reduce((a,b)=>a+b,0)/arr.length;
 });
 const display=(v,axis=false)=>v===null?'无记录':key==='tokens_per_s'?fmt(v):key==='learning_rate'?v.toExponential(axis?1:3):v.toFixed(axis?3:4);
 const line=(data,color,width)=>'<polyline stroke="'+color+'" fill="none" stroke-linejoin="round" stroke-width="'+width+'" points="'+data.map((v,i)=>v===null?'':x(5*(i+1)).toFixed(2)+','+y(v).toFixed(2)).join(' ')+'"/>';
 const lineX=(X,Y,Y2,color)=>'<line x1="'+X+'" y1="'+Y+'" x2="'+X+'" y2="'+Y2+'" stroke="'+color+'"/>';
 const label=(X,Y,str,anchor)=>'<text x="'+X+'" y="'+Y+'" font-size="12" fill="#53696b" text-anchor="'+anchor+'">'+str+'</text>';
 let base='';
 for(let j=0;j<=4;j++){
  const v=bottom+(top-bottom)*j/4;
  base+='<line x1="'+L+'" y1="'+y(v)+'" x2="'+R+'" y2="'+y(v)+'" stroke="#d6e1dd"/>'+label(L-7,y(v)+4,display(v,true),'end');
 }
 const ticks=W<420?[0,1100,2200]:W<730?[0,550,1100,1650,2200]:[0,400,800,1200,1600,2000,2200];
 ticks.forEach(s=>base+=label(x(s),B+22,s,'middle'));
 base+=line(nums,'#92aebb',1.4)+line(average,'#006e61',2.8);
 svg.innerHTML=base+'<g id="pointer"></g>';
 function cursor(){
  const s=Number(step.value),i=s/5-1;
  el('pointer').innerHTML=lineX(x(s),T,B,'#aa5018')+(nums[i]!==null?'<circle r="4" fill="#a64815" cx="'+x(s)+'" cy="'+y(nums[i])+'"/>':'');
  el('reading').textContent='第 '+s+' 步　'+display(nums[i])+'　均值 '+display(average[i]);
 }
 svg.onpointermove=svg.onpointerdown=e=>{step.value=Math.round((e.clientX-svg.getBoundingClientRect().left-L)/(R-L)*440)*5;cursor()};
 step.oninput=cursor;
 cursor();
}
el('series').onchange=plot;
new ResizeObserver(plot).observe(svg);plot();
const links=[...document.querySelectorAll('nav a')];
function active(){
 const target=window.scrollY+window.innerHeight>=document.body.scrollHeight-4?links.at(-1):
 links.filter(a=>el(a.hash.slice(1)).getBoundingClientRect().top<=150).at(-1)||links[0];
 links.forEach(a=>a.classList.toggle('current',a===target));
}
window.addEventListener('scroll',active,{passive:true});active();
