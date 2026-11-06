const token = new URLSearchParams(location.search).get('token') || '';
history.replaceState({}, '', '/');
const $ = (s) => document.querySelector(s);
const labels = {overview:['工作区 / 总览','部署控制台'],device:['工作区 / 设备检查','设备与兼容性'],resources:['工作区 / 组件资源','独立组件管理'],verify:['工作区 / 部署验证','运行状态验证'],safety:['工作区 / 备份与安全','备份与恢复']};
const busyLabels = {doctor:'正在只读检查设备…',verify:'正在验证部署状态…',resources:'正在读取资源清单…',fetch:'正在下载并验证签名…',backup:'正在备份当前组件…',rollback:'正在处理恢复请求…'};
let dialogMode = '';

function esc(value){return String(value ?? '未知').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function icon(id){return `<svg><use href="#${id}"/></svg>`;}
function status(text,type=''){return `<span class="status ${type}">${esc(text)}</span>`;}
function notify(message,type='success'){const el=$('#alert');el.textContent=message;el.className=`alert ${type}`;clearTimeout(notify.timer);notify.timer=setTimeout(()=>el.classList.add('hidden'),7000);}
function switchView(name){document.querySelectorAll('.view').forEach(v=>v.classList.toggle('active',v.id===`view-${name}`));document.querySelectorAll('.nav-item').forEach(n=>n.classList.toggle('active',n.dataset.view===name));$('#eyebrow').textContent=labels[name][0];$('#page-title').textContent=labels[name][1];window.scrollTo({top:0,behavior:'smooth'});if(name==='resources'&&!$('#resources-result .table-wrap'))run('resources');}

async function run(command,options={}){
  $('#busy-text').textContent=busyLabels[command]||'正在执行…';$('#busy').classList.remove('hidden');
  try{
    const response=await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json','X-HGMS-Token':token},body:JSON.stringify({command,options})});
    const payload=await response.json();
    if(!payload.ok){const e=payload.error||{};throw new Error(`${e.code?`[${e.code}] `:''}${e.message||'操作失败'}${e.details?.manual_action?`\n${e.details.manual_action}`:''}`);}
    const data=payload.data||{};
    if(command==='doctor'){renderDoctor(data);notify('设备检查完成，全程只读。');}
    if(command==='resources')renderResources(data.google_components||[]);
    if(command==='fetch'){renderFetch(data.results||[]);notify('组件已下载并通过包名与 Google 签名校验。');}
    if(command==='verify'){renderVerify(data);notify('验证完成，结果已更新。');}
    if(command==='backup')notify(`备份完成：${data.manifest||''}`);
    if(command==='rollback'){if(data.executed)notify('备份恢复完成。');else notify('恢复计划已生成，未修改设备。');}
    return data;
  }catch(error){notify(error.message,'error');return null;
  }finally{$('#busy').classList.add('hidden');}
}

function renderDoctor(data){
  const d=data.device||{}, packages=Object.values(data.packages||{});
  $('#device-chip').innerHTML=`<span class="dot ${d.compatible?'':'neutral'}"></span>${esc(d.model)} · ${esc(d.harmonyos)}`;
  $('#device-empty').classList.add('hidden');const result=$('#device-result');result.classList.remove('hidden');
  const compat=d.is_harmony_next?['不支持','bad']:d.compatible?['基础兼容','ok']:['不兼容','bad'];
  result.innerHTML=`<div class="result-grid"><article class="result-card"><h3>设备型号</h3><div class="big">${esc(d.model)}</div><p>${d.within_tested_scope?'在人工实测范围内':'尚未人工实测此型号 / 版本组合'}</p></article><article class="result-card"><h3>兼容性</h3><div class="big">${status(compat[0],compat[1])}</div><p>Android ${esc(d.android)} · SDK ${esc(d.sdk)} · ${esc(d.abi)}</p></article><article class="result-card wide"><h3>系统版本</h3><div class="big">HarmonyOS ${esc(d.harmonyos)}</div>${(d.warnings||[]).map(w=>`<p>${esc(w)}</p>`).join('')||'<p>未发现兼容性警告。</p>'}</article><article class="result-card wide"><h3>当前相关组件 · ${packages.length}</h3>${packages.length?`<ul class="detail-list">${packages.map(p=>`<li><span>${esc(p.package)}</span><strong>${esc(p.version_name)} ${p.disabled_user?status('已停用','warn'):''}</strong></li>`).join('')}</ul>`:'<p>未检测到相关 Google / microG 组件。</p>'}</article></div>`;
}
function resourceRows(items){return `<div class="table-wrap"><table><thead><tr><th>组件</th><th>锁定版本</th><th>格式 / 最低 API</th><th>来源</th></tr></thead><tbody>${items.map(p=>`<tr><td><strong>${esc(p.display_name)}</strong><small>${esc(p.package)}</small></td><td><strong>${esc(p.version_name)}</strong><small>${esc(p.variant)}</small></td><td>.${esc(p.format)}<small>API ${esc(p.min_api)}+</small></td><td><a class="text-link" href="${esc(p.variant_url)}" target="_blank" rel="noreferrer">APKMirror ${icon('i-arrow')}</a></td></tr>`).join('')}</tbody></table></div>`;}
function renderResources(items){$('#resources-result').innerHTML=resourceRows(items);}
function renderFetch(items){$('#resources-result').innerHTML=`<div class="table-wrap"><table><thead><tr><th>组件</th><th>状态</th><th>SHA-256</th><th>安装规划</th></tr></thead><tbody>${items.map(p=>`<tr><td><strong>${esc(p.package)}</strong></td><td>${status('签名已验证','ok')}</td><td><code>${esc((p.sha256||'').slice(0,20))}…</code></td><td>${esc((p.installation||[]).join(' '))}</td></tr>`).join('')}</tbody></table></div>`;}
function renderVerify(data){
  const state=data.status==='ok'?['验证通过','ok']:data.status==='warning'?['需要关注','warn']:['验证未通过','bad'];
  const comps=Object.entries(data.components||{});
  $('#verify-result').innerHTML=`<div class="result-grid"><article class="result-card"><h3>总体状态</h3><div class="big">${status(state[0],state[1])}</div><p>${esc(data.device?.model)} · HarmonyOS ${esc(data.device?.harmonyos)}</p></article><article class="result-card"><h3>FCM 推送通道</h3><div class="big">${data.fcm_5228?.status==='connected'?status('已连接','ok'):status(data.fcm_5228?.status,'warn')}</div><p>Google 5228 端口${data.fcm_5228?.reason?` · ${esc(data.fcm_5228.reason)}`:''}</p></article><article class="result-card wide"><h3>组件状态</h3><ul class="detail-list">${comps.map(([name,p])=>`<li><span>${esc(name)}</span><strong>${esc(p.version_name||'未安装')} ${status(p.status,p.status==='ok'?'ok':p.status==='updated'?'':'warn')}</strong></li>`).join('')}<li><span>GSF 状态</span><strong>${esc(data.gsf?.status)} ${data.gsf?.disabled_user===true?status('符合教程预期','ok'):status('请检查','warn')}</strong></li></ul></article></div>`;
}

function openDialog(mode){dialogMode=mode;const backup=mode==='backup';$('#dialog-title').textContent=backup?'创建组件备份':'从备份恢复';$('#dialog-description').textContent=backup?'选择一个不存在或为空的目录。操作仅拉取 APK，不卸载应用。':'先填写 manifest.json 路径可生成计划；只有同时输入确认文字才会实际恢复。';$('#dialog-label').textContent=backup?'备份目录':'manifest.json 完整路径';$('#dialog-input').value='';$('#dialog-input').placeholder=backup?'例如：D:\\HGMS-Backup':'例如：D:\\HGMS-Backup\\manifest.json';$('#confirm-wrap').classList.toggle('hidden',backup);$('#confirm-input').classList.toggle('hidden',backup);$('#confirm-input').value='';$('#dialog-submit').textContent=backup?'开始备份':'生成恢复计划';$('#input-dialog').showModal();setTimeout(()=>$('#dialog-input').focus(),50);}
$('#backup-open').addEventListener('click',()=>openDialog('backup'));$('#rollback-open').addEventListener('click',()=>openDialog('rollback'));
$('#input-form').addEventListener('submit',async e=>{if(e.submitter?.value==='cancel')return;e.preventDefault();const value=$('#dialog-input').value.trim();if(!value)return;const confirmation=$('#confirm-input').value;const mode=dialogMode;$('#input-dialog').close();await run(mode,mode==='backup'?{output:value}:{manifest:value,apply:confirmation==='确认恢复',confirmation});});
document.addEventListener('click',e=>{const nav=e.target.closest('[data-view]');if(nav)switchView(nav.dataset.view);const target=e.target.closest('[data-view-target]');if(target)switchView(target.dataset.viewTarget);const action=e.target.closest('[data-action]');if(action){const name=action.dataset.action;if(name==='fetch-offline')run('fetch',{offline:true});else run(name);}});
