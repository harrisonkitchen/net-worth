"""Net Worth: rebuilds the site's data from SportsDataverse box scores (CC BY 4.0).
Usage: python3 build.py public
Writes days.json (every rating date), data.json (past seasons) and last.json (a small status file)."""
import pandas as pd,numpy as np,sys,json,re,os,datetime,unicodedata
_t=datetime.date.today();S=_t.year+(_t>=datetime.date(_t.year,10,27)) # a season is named for the year it ends in
B='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_%s_boxscores/%s_box_%d.csv'
R=dict(minutes='mp',field_goals_made='fg',field_goals_attempted='fga',three_point_field_goals_made='p3',three_point_field_goals_attempted='p3a',free_throws_made='ft',free_throws_attempted='fta',offensive_rebounds='orb',defensive_rebounds='drb',assists='ast',steals='stl',blocks='blk',turnovers='tov',fouls='pf',points='pts')
C=list(R.values());TM=dict(SA='SAS',NO='NOP',GS='GSW',NY='NYK',UTAH='UTA',WSH='WAS',BKN='BRK',PHX='PHO',CHA='CHO')
def load(kind,path=None):
    f=path or B%(kind,kind,S);d=pd.read_csv(f,low_memory=False);return d[d.season_type==2].drop_duplicates(['game_id','athlete_id'] if kind=='player' else ['game_id','team_id'])
def prep(p):
    p=p[pd.to_numeric(p.minutes,errors='coerce')>0].rename(columns=R).copy();p[C+['plus_minus']]=p[C+['plus_minus']].apply(pd.to_numeric,errors='coerce').fillna(0)
    p['g']=1;t=p.groupby(['game_id','team_id'])[C].sum().reset_index();s=p.groupby(['game_id','team_id']).agg(opp=('opponent_team_id','first'),mar=('team_score','first'),os=('opponent_team_score','first'),date=('game_date','first')).reset_index()
    t=t.merge(s,on=['game_id','team_id']);t['mar']=t.mar-t.os;o=t[['game_id','team_id']+C].rename(columns={c:'o_'+c for c in C}).rename(columns={'team_id':'opp'});t=t.merge(o,on=['game_id','opp'])
    f=lambda a,b:t[a+'fga']+.4*t[a+'fta']-1.07*(t[a+'orb']/(t[a+'orb']+t[b+'drb']))*(t[a+'fga']-t[a+'fg'])+t[a+'tov']
    t['poss']=.5*(f('','o_')+f('o_',''));t['gm']=1;return p,t
def div(a,b):return (a/b.where(b!=0)).fillna(0)
def rates(p,t):
    """p,t: player and team game rows up to a date -> one row per player with BPM, WS/48, on-off etc."""
    T=t.groupby('team_id')[C+['o_'+c for c in C]+['poss','mar','gm']].sum();L=T.sum();ppp=L.pts/L.poss
    a=p.groupby(['athlete_id','team_id'])[C+['plus_minus','g']].sum().reset_index();q=T.add_prefix('T_').loc[a.team_id].reset_index(drop=True);a=pd.concat([a,q],axis=1)
    pos=p.groupby('athlete_id').athlete_position_abbreviation.last();a['ps']=a.athlete_id.map(pos).map(lambda x:{'PG':1,'SG':2,'G':1.5,'SF':3,'F':3.5,'PF':4,'C':5}.get(x,3))
    m=a.mp;M=a.T_mp/5;ms=m/M;tp=a.T_poss*ms # player's team possessions
    # win shares (Oliver)
    qa=ms*1.14*(a.T_ast-a.ast)/a.T_fg+div(a.T_ast*ms-a.ast,(a.T_fg*ms-a.fg).where(lambda v:v.abs()>.5,.5))*(1-ms);qa=qa.clip(0,1.2)
    ef=div(a.pts-a.ft,2*a.fga);oe=((a.T_pts-a.T_ft)-(a.pts-a.ft))/(2*(a.T_fga-a.fga));fp=div(a.ft,a.fta);TF=1-(1-a.T_ft/a.T_fta)**2
    sc=a.T_fg+TF*a.T_fta*.4;orp=a.T_orb/(a.T_orb+a.T_o_drb);pl=sc/(a.T_fga+.4*a.T_fta+a.T_tov);w=(1-orp)*pl/((1-orp)*pl+orp*(1-pl))
    k=1-(a.T_orb/sc)*w*pl;fgp=a.fg*(1-.5*ef*qa);asp=.5*oe*a.ast;ftp=(1-(1-fp)**2)*.4*a.fta;obp=a.orb*w*pl
    tot=(fgp+asp+ftp)*k+obp+(a.fga-a.fg)*(1-1.07*orp)+(1-fp)**2*.4*a.fta+a.tov
    pp=(2*(a.fg+.5*a.p3)*(1-.5*ef*qa)+2*((a.T_fg-a.fg+.5*(a.T_p3-a.p3))/(a.T_fg-a.fg))*asp+a.ft)*k+obp*a.T_pts/sc
    mpw=.32*(L.pts/L.gm)*((a.T_poss/a.T_gm)/(L.poss/L.gm));a['ows']=(pp-.92*ppp*tot)/mpw
    df=a.T_o_fg/a.T_o_fga;dor=a.T_o_orb/(a.T_o_orb+a.T_drb);fw=df*(1-dor)/(df*(1-dor)+(1-df)*dor)
    st=a.stl+a.blk*fw*(1-1.07*dor)+a.drb*(1-fw)+((a.T_o_fga-a.T_o_fg-a.T_blk)*fw*(1-1.07*dor)+a.T_o_tov-a.T_stl)*m/a.T_mp+a.pf/a.T_pf*.4*a.T_o_fta*(1-a.T_o_ft/a.T_o_fta)**2
    dr=100*a.T_o_pts/a.T_poss;ds=a.T_o_pts/(a.T_o_fg+(1-(1-a.T_o_ft/a.T_o_fta)**2)*a.T_o_fta*.4);sp=st*a.T_o_mp/(a.T_poss*m)
    a['dws']=m/a.T_mp*a.T_poss*(1.08*ppp-(dr+.2*(100*ds*(1-sp)-dr))/100)/mpw
    # BPM 2.0
    s=lambda c,d:div(a[c],a['T_'+d]*ms)/5*ms # share of team total
    sh=lambda c:a[c]/(a['T_'+c]*ms)/1 # relative to team per on-court minute (1 = whole team)
    a['trb'],a['T_trb']=a.orb+a.drb,a.T_orb+a.T_drb
    def adj(v,z,n,avg):
        v=(v*m+z*n)/(m+n)
        for _ in range(3):
            e=(v*m).groupby(a.team_id).transform('sum')/m.groupby(a.team_id).transform('sum');v=(v-(e-avg)).clip(1,5)
        return v
    P=adj(2.130+8.668*sh('trb')-2.486*sh('stl')+.992*sh('pf')-3.536*sh('ast')+1.667*sh('blk'),a.ps,50,3)
    ts=a.fga+.44*a.fta;tts=a.T_fga+.44*a.T_fta;te=a.T_pts/tts;thr=a.pts-ts*(te-.33);tthr=a.T_pts-tts*(te-.33)
    O=adj(6-6.642*sh('ast')-8.544*thr/(tthr*ms),4.0,50,3)
    h=lambda c:100*a[c]/tp;x=(P-1)/4;y=(O-1)/4;ap=100*(div(a.pts,ts)-te+1)*ts/tp;ap=ap.fillna(0);mix=lambda u,v,r:u+(v-u)*r
    raw=.860*ap+mix(-.560,-.780,y)*h('fga')+mix(-.246,-.343,y)*h('fta')+.389*h('p3')+mix(.580,1.034,x)*h('ast')-.964*h('tov')+mix(.613,.181,x)*h('orb')+mix(.116,.181,x)*h('drb')+mix(1.369,1.008,x)*h('stl')+mix(1.327,.703,x)*h('blk')-.367*h('pf')
    raw+=np.where(P<3,-.818*(3-P)/2,0)+mix(-2.774,2.774,y)
    rt=100*a.T_mar/a.T_poss;rm=m/a.g;lo=(m+0)/(m+60);raw=raw*lo+(1-lo)*(raw.clip(-8,8)*0-4) # calm tiny samples
    a['bpm']=raw+(rt-(raw*ms).groupby(a.team_id).transform('sum'))/5
    a['off_p'],a['off_m']=(a.T_poss-tp).clip(lower=0),a.T_mar-a.plus_minus;a['tp']=tp
    for c in('bpm',):a[c+'w']=a[c]*m
    a['oo']=100*a.plus_minus/tp-div(100*a.off_m,a.off_p.where(a.off_p>5,0));a['oow']=a.oo*m
    r=a.groupby('athlete_id')[C+['g','ows','dws','bpmw','oow','tp']].sum();z=r.mp;H=lambda c:100*r[c]/r.tp
    p3=(2/(1+np.exp(-H('p3a')))-1)*div(r.p3,r.p3a);bc=(H('ast')*.1843+(H('pts')+H('tov'))*.0969-2.3021*p3+.0582*H('ast')*(H('pts')+H('tov'))*p3-1.1942).clip(0,30)
    ld=((H('ast')-.38*bc)*.75+H('fga')+.44*H('fta')+bc+H('tov')).clip(5,75);b=z>=z.max()*.35
    o=pd.DataFrame(dict(mp=z,bpm=1.04*r.bpmw/z-.3,o48=r.ows/z*48+.005,d48=r.dws/z*48,oo=r.oow/z,mpg=z/r.g,zl=((ld-ld[b].mean())/ld[b].std()).clip(-3,3)));return o

AL={'nahshon hyland':'bones hyland','alexandre sarr':'alex sarr','nicolas claxton':'nic claxton','ronald holland':'ron holland','carlton carrington':'bub carrington'}
def key(n):
    n=re.sub(r' (jr|sr|ii|iii|iv)$','',re.sub(r'[^a-z ]','',unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower())).strip();return AL.get(n,n)
M0=[-2.0516, 0.0294, 0.0453, -2.7498, 16.2338, -0.4775] # typical low-minute player: BPM, OWS/48, DWS/48, on-off, minutes a game, load
def priors():
    """Past three seasons, blended. Last season counts 20%, the one before 4%; past BPM fades 40% a year."""
    global S;now=S;Y={}
    for y in(now-3,now-2,now-1):
        S=y;p,t=prep(load('player'));r=rates(p,t);r['k']=p.groupby('athlete_id').athlete_display_name.last().reindex(r.index).map(key);Y[y]=r.drop_duplicates('k').set_index('k')
    S=now;out={}
    for k in sorted(set().union(*[set(r.index) for r in Y.values()])):
        w=a=b=0;s=np.zeros(6)
        for y,r in Y.items():
            if k in r.index:
                x=r.loc[k];g=now-1-y;c=x.mp*(.2,.04,0)[g];w+=c;s+=c*x[['bpm','o48','d48','oo','mpg','zl']].values.astype(float);m=x.mp*.6**g;a+=m*x.bpm;b+=m
        out[k]=[round(float(w),1)]+[round(float(v),2) for v in s]+[round(float((a-1000)/(b+500)),2)]
    return dict(m0=M0,priors=out)
def main(out):
    p,t=prep(load('player'));dates=sorted(d for d in p.game_date.unique() if d>='%d-10-27'%(S-1))
    i=p.sort_values('game_date').groupby('athlete_id').agg(n=('athlete_display_name','last'),t=('team_abbreviation','last'),s=('athlete_position_abbreviation','last'));i['n']=i.n.replace({"Nah'Shon Hyland":'Bones Hyland'})
    ix={a:k for k,a in enumerate(i.index)};days=[]
    for k,d in enumerate(dates):
        r=rates(p[p.game_date<=d],t[t.date<=d]);assert r.notna().all().all(),d
        if k:on=set(p[p.game_date==d].team_id);r=r[r.index.isin(p[(p.game_date<=d)&p.team_id.isin(on)].athlete_id)]
        days.append([[ix[a],int(v.mp),round(v.bpm,1),round(v.o48,3),round(v.d48,3),round(v.oo,1),round(v.mpg,1),round(v.zl,2)] for a,v in r.iterrows()])
    assert dates,'no games to rate yet'
    st=dict(season=S,last=dates[-1],games=int(p.game_id.nunique()),players=len(i));f=out+'/last.json';old=json.load(open(f)) if os.path.exists(f) else {}
    if old.get('season',S)==S and st['games']<old.get('games',0):sys.exit('Source has fewer games than the site already shows. Keeping the current site.')
    json.dump(priors(),open(out+'/data.json','w'),separators=(',',':'))
    json.dump(dict(players=[[x.n,TM.get(x.t,x.t),x.s] for x in i.itertuples()],dates=dates,days=days),open(out+'/days.json','w'),ensure_ascii=False,separators=(',',':'))
    json.dump(st,open(f,'w'));print(st)
if __name__=='__main__':main(*sys.argv[1:])
