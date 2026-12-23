class TapoPlayback extends HTMLElement {
  static filters = [
    ['all','Alle','view-grid-outline'],
    ['motion','Bewegung','motion-sensor'],
    ['person','Person','account-outline'],
    ['vehicle','Fahrzeug','car-outline'],
    ['pet','Tier','paw']
  ];
  constructor() {
    super();
    this.attachShadow({mode:'open'});
    this.seq=0;
    this.selected=new Set();
    this.$=s=>this.shadowRoot.querySelector(s);
    this.onHide=()=>{
      if(!this.$('dialog')?.open)return;
      if(document.hidden){this.stop();this.clearPreviews()}
      else if(this.$('#rows').childElementCount)this.observePreviews();
      else this.list();
    };
  }
  set hass(v){ this.ha=v; }
  setConfig(config){
    this.cfg=config;
    if(this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML=`
    <style>
    :host{display:block;color:var(--primary-text-color);font:inherit}
    *{box-sizing:border-box}button,input{color:inherit;font:inherit;border:0;border-radius:12px;background:var(--secondary-background-color,#242424);min-height:44px;padding:8px 12px;cursor:pointer}
    button{display:flex;gap:10px;align-items:center;justify-content:center}button:active{opacity:.7}
    #open{width:100%;background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--divider-color);font-weight:500}
    ha-icon{color:var(--primary-color);--mdc-icon-size:21px}
    dialog{border:none;border-radius:22px;background:var(--card-background-color,#1c1c1c);color:inherit;width:min(94vw,540px);max-width:96vw;padding:16px;max-height:92dvh;overflow:auto;overscroll-behavior:contain}
    dialog::backdrop{background:#0009}
    header,nav{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:12px}
    header{font-size:18px;font-weight:600}input{min-width:0;flex:1;text-align:center;color-scheme:light dark}
    video{display:block;width:100%;max-height:40dvh;aspect-ratio:16/9;background:#080808;border-radius:12px}
    [hidden]{display:none!important}
    #rows{max-height:38dvh;overflow:auto;overscroll-behavior:contain}
    #rows button{background:transparent;width:100%;border-radius:0;border-top:1px solid var(--divider-color);font-variant-numeric:tabular-nums;justify-content:flex-start}
    #rows button[aria-current=true]{background:color-mix(in srgb,var(--primary-color) 14%,transparent)}
    #rows button{padding:9px 4px;gap:12px}
    .preview{position:relative;display:grid;place-items:center;overflow:hidden;border-radius:9px;
      flex:0 0 clamp(80px,27vw,112px);aspect-ratio:16/9;background:var(--secondary-background-color)}
    .preview img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
    .preview img:not([src]){display:none}
    .preview ha-icon{position:relative}
    .preview img[src]+ha-icon{position:absolute;bottom:3px;left:4px;color:white;
      --mdc-icon-size:18px;filter:drop-shadow(0 1px 3px #000)}
    .times{display:flex;flex-direction:column;align-items:flex-start;gap:3px;font-size:15px}
    .times span+span{font-size:13px;color:var(--secondary-text-color)}
    small{color:var(--secondary-text-color);margin-left:auto}
    p{font-size:14px;line-height:1.45;margin:10px 0;color:var(--secondary-text-color)}
    #filters{display:grid;grid-template-columns:repeat(5,minmax(46px,1fr));gap:4px;overflow-x:auto}
    #filters button{padding:7px 1px;flex-direction:column;gap:4px;font-size:clamp(10px,2.85vw,12px);border:1px solid transparent}
    #filters button[aria-pressed=true]{color:var(--primary-color);border-color:currentColor;font-weight:600;background:color-mix(in srgb,currentColor 12%,transparent)}
    #filters button:disabled{opacity:.42;cursor:default}
    #filters ha-icon{color:inherit;--mdc-icon-size:20px}
    #stop:not([hidden]) ~ #filters{display:none}
    .details{margin-left:auto;display:grid;gap:4px;justify-items:end}
    .events{display:flex;flex-wrap:wrap;justify-content:end;max-width:70px;gap:2px}
    .events:empty{display:none}
    .events ha-icon{--mdc-icon-size:15px}
    #stop{width:100%;margin-top:5px}
    </style>
    <button id="open"><ha-icon icon="mdi:play-box-multiple-outline"></ha-icon>Aufzeichnungen</button>
    <dialog aria-label="Kameraaufzeichnungen"><header><span></span><button id="close" aria-label="Schließen">✕</button></header>
    <nav><button id="prev" aria-label="Vortag">‹</button><input type="date" aria-label="Tag"><button id="next" aria-label="Folgetag">›</button><button id="reload" aria-label="Aktualisieren"><ha-icon icon="mdi:refresh"></ha-icon></button></nav>
    <video hidden muted controls playsinline></video><button hidden id="stop">Wiedergabe beenden</button>
    <div id="filters" role="group" aria-label="Ereignisfilter" hidden></div>
    <p role="status"></p><div id="rows"></div></dialog>`;
    const q=this.$, dialog=q('dialog');
    for(const [key,label,icon] of TapoPlayback.filters){
      const button=document.createElement('button');
      button.dataset.key=key;
      button.setAttribute('aria-label',label);
      button.innerHTML='<ha-icon aria-hidden="true" icon="mdi:'+icon+'"></ha-icon>'+label;
      button.onclick=()=>{
        if(key==='all')this.selected.clear();
        else if(this.selected.has(key))this.selected.delete(key);
        else this.selected.add(key);
        this.applyFilters();
      };
      q('#filters').append(button);
    }
    q('#open').onclick=e=>{
      e.stopPropagation();
      q('header span').textContent=this.cfg.name+' · Aufzeichnungen';
      q('input').max=q('input').value=this.today();
      dialog.showModal(); this.list();
    };
    q('#close').onclick=()=>dialog.close();
    dialog.onclose=()=>{this.stop();this.clearPreviews();q("#rows").replaceChildren()};
    dialog.onclick=e=>e.stopPropagation();
    q('#stop').onclick=()=>this.stop(true);
    q('#prev').onclick=()=>{q('input').stepDown();this.list()};
    q('#next').onclick=()=>{q('input').stepUp();this.list()};
    q('#reload').onclick=q('input').onchange=()=>this.list();
  }
  today(){
    return new Date().toLocaleDateString('sv-SE',{timeZone:this.ha.config.time_zone});
  }
  connectedCallback(){document.addEventListener('visibilitychange',this.onHide)}
  disconnectedCallback(){
    document.removeEventListener('visibilitychange',this.onHide);
    if(this.$('dialog')?.open)this.$('dialog').close();
    this.stop();
    this.clearPreviews();
  }
  releaseImage(row){
    const img=row.querySelector('img');
    if(img?.hasAttribute('src')){
      URL.revokeObjectURL(img.src);
      img.removeAttribute('src');
    }
  }
  clearPreviews(){
    this.observer?.disconnect();
    this.observer=null;
    this.previewRequest?.abort();
    this.previewRequest=null;
    clearTimeout(this.previewTimer);
    this.visible?.forEach(row=>this.releaseImage(row));
    this.visible=new Set();
  }
  observePreviews(){
    this.clearPreviews();
    if(!this.$('dialog')?.open||document.hidden||!window.IntersectionObserver)return;
    const observer=this.observer=new IntersectionObserver(entries=>{
      if(this.observer!==observer)return;
      for(const {target:row,isIntersecting,intersectionRatio} of entries){
        if(isIntersecting && intersectionRatio>0){
          this.visible.add(row);
        }else{
          this.visible.delete(row);
          this.releaseImage(row);
          if(this.previewRequest?.row===row)this.previewRequest.abort();
        }
      }
      clearTimeout(this.previewTimer);
      this.previewTimer=setTimeout(()=>this.loadVisible(),120);
    },{threshold:[0,0.01]});
    for(const row of this.$('#rows').children)if(!row.hidden)observer.observe(row);
  }
  async loadVisible(){
    if(!this.observer||this.previewRequest||document.hidden||!this.$('dialog').open)return;
    const row=[...this.visible].find(r=>!r.unavailable&&!r.querySelector('img').hasAttribute('src'));
    if(!row)return;
    const request=this.previewRequest=new AbortController();
    request.row=row;
    let delay=0;
    try{
      const response=await this.ha.fetchWithAuth('/api/tapo_playback/thumbnail',{
        method:'POST',cache:'no-store',signal:request.signal,
        headers:{'Content-Type':'application/json'},body:JSON.stringify({token:row.clipToken})
      });
      if(response.status===409 && (row.retries||0)<2){
        row.retries=(row.retries||0)+1;delay=450;
      }else if(response.status===200 && response.headers.get('content-type')?.startsWith('image/jpeg')){
        const blob=await response.blob();
        if(!request.signal.aborted && this.visible.has(row)){
          const img=row.querySelector('img');
          img.onerror=()=>{row.unavailable=true;this.releaseImage(row)};
          img.src=URL.createObjectURL(blob);
        }
      }else row.unavailable=true;
    }catch(e){if(!request.signal.aborted)row.unavailable=true}
    finally{
      if(this.previewRequest===request){
        this.previewRequest=null;
        clearTimeout(this.previewTimer);
        this.previewTimer=setTimeout(()=>this.loadVisible(),delay);
      }
    }
  }
  stop(resume=false){
    ++this.seq;
    this.abort?.abort();this.abort=null;
    const q=this.$,v=q('video');
    if(!v)return;
    v.onerror=null;v.onended=null;v.pause();v.removeAttribute('src');v.load();
    if(this.url)URL.revokeObjectURL(this.url);this.url=null;
    q('#stop').hidden=v.hidden=true;
    q('[aria-current]')?.removeAttribute('aria-current');
    q('p').textContent=this.summary||'';
    if(resume)this.observePreviews();
  }
  applyFilters(){
    const q=this.$, rows=q('#rows'), active=this.selected;
    let count=0;
    for(const row of rows.children){
      row.hidden=active.size>0&&!row.kinds.some(k=>active.has(k));
      if(!row.hidden)count++;
    }
    for(const button of q('#filters').children){
      const key=button.dataset.key;
      button.setAttribute('aria-pressed',String(key==='all'?!active.size:active.has(key)));
      button.disabled=key!=='all'&&!this.available.has(key);
    }
    q('#filters').hidden=!this.available.size;
    this.summary=active.size?count+' von '+rows.childElementCount+' Aufnahmen':
      (this.total===1?'1 Aufnahme':this.total+' Aufnahmen')+' · Neueste zuerst';
    if(this.total>rows.childElementCount)this.summary+=' · Auswahl auf die neuesten '+rows.childElementCount+' begrenzt';
    if(!this.total)this.summary='Keine Aufnahmen an diesem Tag.';
    q('p').textContent=this.summary;
    rows.scrollTop=0;
    this.observePreviews();
  }
  async list(){
    this.stop();this.clearPreviews();
    const q=this.$,seq=this.seq,day=q('input').value;
    q('#rows').replaceChildren();this.summary='';
    q('#filters').hidden=true;
    this.selected.clear();
    this.available=new Set();
    q('#next').disabled=day>=this.today();
    if(!day||day>this.today()){q('p').textContent='Bitte einen gültigen Tag wählen.';return}
    q('p').textContent='SD-Karte wird gelesen …';
    try{
      const data=await this.ha.callWS({type:'tapo_playback/list',entity_id:this.cfg.entity,day});
      if(seq!==this.seq)return;
      this.total=data.total;
      const fmt=new Intl.DateTimeFormat('de-DE',{timeZone:this.ha.config.time_zone,timeStyle:'medium'});
      const rows=document.createDocumentFragment();
      for(const c of data.clips){
        const b=document.createElement('button');
        b.clipToken=c.token;
        b.innerHTML='<span class="preview"><img alt=""><ha-icon icon="mdi:play-circle-outline"></ha-icon></span><span class="times"><span></span><span></span></span><span class="details"><small></small><span class="events"></span></span>';
        b.kinds=[];
        for(const [key,label,icon] of TapoPlayback.filters){
          if(key==='all'||!Array.isArray(c.events)||!c.events.includes(key))continue;
          this.available.add(key);
          b.kinds.push(key);
          const badge=document.createElement('ha-icon');
          badge.setAttribute('icon','mdi:'+icon);
          badge.setAttribute('aria-label',label);
          badge.setAttribute('role','img');
          badge.title=label;
          b.querySelector('.events').append(badge);
        }
        c.label=fmt.format(c.start*1000);
        b.querySelector('.times span').textContent=c.label;
        b.querySelector('.times span+span').textContent='bis '+fmt.format((c.start+c.duration)*1000);
        b.querySelector('small').textContent=Math.floor(c.duration/60)+':'+String(c.duration%60).padStart(2,'0');
        b.onclick=()=>this.play(c,b,!!this.cfg.transcode);
        rows.appendChild(b);
      }
      q('#rows').replaceChildren(rows);
      this.applyFilters();
    } catch(e){if(seq===this.seq)q('p').textContent=e.message||'Kamera nicht erreichbar.'}
  }
  async play(c,b,transcode){
    this.stop();this.clearPreviews();
    const q=this.$,seq=this.seq,v=q('video'),abort=this.abort=new AbortController();
    const {signal}=abort;
    const once=(el,name)=>new Promise((resolve,reject)=>{
      const cancel=()=>{clean();reject(new Error('Abbruch'))};
      const ready=()=>{clean();resolve()};
      const clean=()=>{el.removeEventListener(name,ready);el.removeEventListener('error',cancel);signal.removeEventListener('abort',cancel)};
      el.addEventListener(name,ready);el.addEventListener('error',cancel);signal.addEventListener('abort',cancel,{once:true});
    });
    const fail=msg=>{if(seq===this.seq){this.stop(true);q('p').textContent=msg}};
    if(!window.MediaSource){fail('Dieser Browser unterstützt MediaSource nicht.');return}
    b.setAttribute('aria-current','true');
    v.hidden=q('#stop').hidden=false;
    q('p').textContent='Aufnahme wird geöffnet …';
    try{
      const ms=new MediaSource();
      const ready=once(ms,'sourceopen');
      v.src=this.url=URL.createObjectURL(ms);
      await ready;
      const res=await this.ha.fetchWithAuth('/api/tapo_playback/video',{
        method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',signal,
        body:JSON.stringify({token:c.token,transcode})
      });
      if(!res.ok){
        fail(res.status===409?'Kamera belegt. Bitte kurz warten.':res.status===403?'Bitte die Liste aktualisieren.':'Die Kamera konnte die Aufnahme nicht öffnen.');return;
      }
      const reader=res.body.getReader();
      let init=new Uint8Array(0),sb,started=false;
      v.onerror=()=>fail('Videodekodierung fehlgeschlagen.');
      v.onended=()=>{if(seq===this.seq)this.stop(true)};
      for(;;){
        const {done,value}=await reader.read();
        if(seq!==this.seq)return;
        if(done)break;
        let part=value;
        if(!sb){
          const all=new Uint8Array(init.length+value.length);
          all.set(init);all.set(value,init.length);init=all;
          let codec='';
          for(let i=0;i+8<=init.length;i++){
            if(init[i]!==97||init[i+1]!==118||init[i+2]!==99||init[i+3]!==67)continue;
            codec='avc1.'+[...init.slice(i+5,i+8)].map(n=>n.toString(16).padStart(2,'0')).join('');break;
          }
          if(!codec && init.length<65536)continue;
          const mime='video/mp4; codecs="'+codec+'"';
          if(!codec||!MediaSource.isTypeSupported(mime)){
            if(!transcode){this.stop();const id=this.seq;await new Promise(r=>setTimeout(r,1400));if(id===this.seq)return this.play(c,b,true);return}
            fail('Videoformat nicht unterstützt.');return;
          }
          sb=ms.addSourceBuffer(mime);part=init;init=null;
        }
        if(sb.buffered.length && v.currentTime-sb.buffered.start(0)>35){
          sb.remove(0,v.currentTime-20);await once(sb,'updateend');
        }
        while(sb.buffered.length && sb.buffered.end(sb.buffered.length-1)-v.currentTime>18){
          await new Promise(r=>setTimeout(r,300));if(seq!==this.seq)return;
        }
        sb.appendBuffer(part);await once(sb,'updateend');
        if(!started&&sb.buffered.length){
          started=true;q('p').textContent=c.label+' · Video ohne Ton';
          v.play().catch(()=>{if(seq===this.seq)q('p').textContent='Zum Starten auf ▶ tippen.'});
        }
      }
      if(!started){fail('Keine abspielbaren Videodaten empfangen.');return}
      if(ms.readyState==='open')ms.endOfStream();
    }catch(e){if(!signal.aborted)fail('Wiedergabe unterbrochen. Bitte erneut versuchen.')}
  }
  getCardSize(){return 1}
}
if(!customElements.get('tapo-playback'))customElements.define('tapo-playback',TapoPlayback);
