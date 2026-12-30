// Rating maths. A row is [name, team, position, minutes, BPM, OWS/48, DWS/48, on-off, minutes per game, load z-score, DARKO or null].
(function(g){
const AL={'nahshon hyland':'bones hyland','alexandre sarr':'alex sarr','nicolas claxton':'nic claxton','ronald holland':'ron holland','carlton carrington':'bub carrington'};
const key=s=>{s=String(s).normalize('NFKD').replace(/[^\x00-\x7f]/g,'').toLowerCase().replace(/[^a-z ]/g,'').replace(/ (jr|sr|ii|iii|iv)$/,'').trim();return AL[s]||s};
const wm=(v,w)=>{let a=0,b=0;v.forEach((x,i)=>{a+=x*w[i];b+=w[i]});return a/b},wsd=(v,w)=>{const m=wm(v,w);return Math.sqrt(wm(v.map(x=>(x-m)**2),w))};
const zs=(v,u)=>{const m=u.reduce((a,b)=>a+b,0)/u.length,s=Math.sqrt(u.reduce((a,b)=>a+(b-m)**2,0)/(u.length-1))||1;return v.map(x=>(x-m)/s)};
function rate(rows,D,W){
 const P=rows.filter(r=>r[3]>=1),mx=Math.max(...P.map(r=>r[3])),I=P.map((r,i)=>r[3]>=mx*.4?i:-1).filter(i=>i>=0),on=v=>I.map(i=>v[i]);if(I.length<3)return[];
 // The scale (average 50) comes from regulars, players with 40% of the league-high minutes. Everyone is rated on it.
 const mp=P.map(r=>r[3]),w=W.dk/100,a=W.game/100;
 const B=P.map(r=>{const p=W.past>0&&D.priors[key(r[0])]||[0,0,0,0,0,0,0,-2],t=r[3]+p[0]+300;return{x:[0,1,2,3,4,5].map(i=>(r[3]*r[4+i]+p[1+i]+300*D.m0[i])/t),past:p[7]}});
 const L=B.map(({x,past})=>W.bpm*x[0]+W.past*past+W.ows*x[1]+W.dws*x[2]+W.oo*x[3]+W.mpg*x[4]-1.46);
 const om=on(mp),ml=wm(on(L),om),sl=wsd(on(L),om),kn=P.map((r,i)=>r[10]!=null?i:-1).filter(i=>i>=0);
 let ds=L.slice();
 if(kn.length>2){const kv=kn.map(i=>P[i][10]),kw=kn.map(i=>mp[i]),low=Math.min(-.4,wm(kv,kw)),d=P.map(r=>r[10]??low),md=wm(on(d),om),sd=wsd(on(d),om)||1;ds=d.map(v=>(v-md)/sd*sl+ml)}
 const T=L.map((l,i)=>(1-w)*l+w*ds[i]+W.load*B[i].x[5]);
 const now=P.map(r=>(r[4]*r[3]-300)/(r[3]+150)),mn=wm(on(now),om);
 const qr=T.map((t,i)=>(t+3)*B[i].x[4]/48),vr=P.map((r,i)=>((1-w)*(now[i]-mn)+w*ds[i]+W.load*r[9]+3)*r[3]),q=zs(qr,on(qr)),v=zs(vr,on(vr));
 const c=[['BPM',b=>(1-w)*W.bpm*b.x[0]],['Past seasons',b=>(1-w)*W.past*b.past],['Win shares',b=>(1-w)*(W.ows*b.x[1]+W.dws*b.x[2])],['On/off',b=>(1-w)*W.oo*b.x[3]],['Minutes per game',b=>(1-w)*W.mpg*b.x[4]],['DARKO',(b,i)=>w*ds[i]],['Offensive load',b=>W.load*b.x[5]]].filter(([n])=>!(n==='Past seasons'&&!W.past)&&!(n==='DARKO'&&!w)).map(([n,f])=>{const u=B.map(f),m=wm(on(u),om);return[n,u.map(x=>x-m)]});
 return P.map((r,i)=>({key:key(r[0]),name:r[0],team:r[1],pos:r[2],mp:r[3],x:r.slice(4,10),reg:r[3]>=mx*.4,asof:r[11]||null,T:T[i],score:Math.max(1,50+10*(a*q[i]+(1-a)*v[i])),parts:c.map(([n,u])=>[n,u[i]])})).sort((x,y)=>y.score-x.score).map((r,i)=>(r.rk=i+1,r));
}
g.Engine={rate,key};
})(typeof self!=='undefined'?self:globalThis);
