import hashlib, hmac, secrets, time, uuid
from pathlib import Path
from sqlalchemy import (create_engine, MetaData, Table, Column, String, Text, Integer, Float,
                        ForeignKey, UniqueConstraint, select, insert, update, delete, and_, func, event)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url

meta=MetaData()
users=Table('users',meta,Column('id',String(36),primary_key=True),Column('username',String(80),unique=True,nullable=False),Column('password',String(200),nullable=False))
sessions=Table('sessions',meta,Column('token',String(64),primary_key=True),Column('user_id',ForeignKey('users.id'),nullable=False),Column('expires',Float,nullable=False))
conversations=Table('conversations',meta,Column('id',String(36),primary_key=True),Column('user_id',ForeignKey('users.id'),index=True,nullable=False),Column('title',String(100),nullable=False),Column('created',Float,nullable=False))
turns=Table('turns',meta,Column('id',String(36),primary_key=True),Column('conversation_id',ForeignKey('conversations.id',ondelete='CASCADE'),index=True,nullable=False),Column('user_id',ForeignKey('users.id'),index=True,nullable=False),Column('request_id',String(36),nullable=False),Column('text',Text,nullable=False),Column('reply',Text,nullable=False,default=''),Column('status',String(20),nullable=False),Column('source',String(20),nullable=False),Column('intent',String(40),nullable=False,default=''),Column('created',Float,nullable=False),Column('stt_ms',Float,nullable=False,default=0),Column('agent_ms',Float,nullable=False,default=0),Column('tts_ms',Float,nullable=False,default=0),Column('total_ms',Float,nullable=False,default=0),Column('audio_seconds',Float,nullable=False,default=0),Column('input_tokens',Integer,nullable=False,default=0),Column('output_tokens',Integer,nullable=False,default=0),Column('tts_chars',Integer,nullable=False,default=0),Column('estimated_usd',Float),Column('error',String(80),nullable=False,default=''),UniqueConstraint('user_id','request_id'))
usage=Table('usage_slots',meta,Column('id',String(36),primary_key=True),Column('user_id',ForeignKey('users.id'),index=True,nullable=False),Column('created',Float,nullable=False))
escalations=Table('escalations',meta,Column('id',String(36),primary_key=True),Column('turn_id',ForeignKey('turns.id',ondelete='CASCADE'),unique=True,nullable=False),Column('user_id',ForeignKey('users.id'),index=True,nullable=False),Column('status',String(20),nullable=False),Column('created',Float,nullable=False))

# Additive schema: existing turns remain untouched and historical provider is unknown.
turn_telemetry = Table(
    'turn_telemetry', meta,
    Column('turn_id', ForeignKey('turns.id', ondelete='CASCADE'), primary_key=True),
    Column('actual_provider', String(32), nullable=False),
    Column('actual_model', String(200)),
    Column('fallback_reason', String(80)),
    Column('llm_ms', Float),
    Column('load_ms', Float),
    Column('tokens_per_second', Float),
)


def turn_query():
    return select(turns, *[c for c in turn_telemetry.c if c.name != 'turn_id']).select_from(
        turns.outerjoin(turn_telemetry, turns.c.id == turn_telemetry.c.turn_id)
    )


def uid(): return str(uuid.uuid4())
def hash_token(t): return hashlib.sha256(t.encode()).hexdigest()
def password_hash(p,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1,dklen=32).hex()

def verify_password(p,encoded):
    return hmac.compare_digest(password_hash(p,encoded.split(':')[0]),encoded)

class Store:
    def __init__(self,url):
        u=make_url(url)
        if u.get_backend_name()=='sqlite' and u.database not in (None,':memory:'):
            Path(u.database).parent.mkdir(parents=True,exist_ok=True)
        self.engine=create_engine(url,pool_pre_ping=True,connect_args={'timeout':10} if u.get_backend_name()=='sqlite' else {})
        if u.get_backend_name()=='sqlite':
            @event.listens_for(self.engine,'connect')
            def setup(c,_):
                c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA busy_timeout=10000')
        meta.create_all(self.engine)
    def create_user(self,name,pwd):
        if not 3<=len(name)<=80 or not 12<=len(pwd)<=256: raise ValueError('Username 3–80; password 12–256 characters')
        with self.engine.begin() as c: c.execute(insert(users).values(id=uid(),username=name,password=password_hash(pwd)))
    def login(self,name,pwd):
        with self.engine.begin() as c:
            r=c.execute(select(users).where(users.c.username==name)).mappings().first()
            if not verify_password(pwd,r['password'] if r else password_hash('not-a-real-password','00'*16)) or not r: return None
            token=secrets.token_urlsafe(32)
            c.execute(delete(sessions).where(sessions.c.expires<time.time()))
            c.execute(insert(sessions).values(token=hash_token(token),user_id=r['id'],expires=time.time()+8*3600))
            return token
    def user(self,token):
        if not token or len(token)>128: return None
        with self.engine.connect() as c:
            r=c.execute(select(users.c.id,users.c.username).join(sessions).where(sessions.c.token==hash_token(token),sessions.c.expires>time.time())).mappings().first()
            return dict(r) if r else None
    def logout(self,token):
        if token:
            with self.engine.begin() as c: c.execute(delete(sessions).where(sessions.c.token==hash_token(token)))
    def create_conversation(self,user,title):
        r=dict(id=uid(),user_id=user,title=title,created=time.time())
        with self.engine.begin() as c: c.execute(insert(conversations).values(**r))
        return r
    def owns(self,user,cid):
        with self.engine.connect() as c: return c.execute(select(conversations.c.id).where(conversations.c.id==cid,conversations.c.user_id==user)).first() is not None
    def list_conversations(self,user):
        with self.engine.connect() as c: return [dict(r) for r in c.execute(select(conversations).where(conversations.c.user_id==user).order_by(conversations.c.created.desc()).limit(100)).mappings()]
    def history(self,user,cid):
        with self.engine.connect() as c: return [dict(r) for r in reversed(c.execute(turn_query().where(turns.c.user_id==user,turns.c.conversation_id==cid).order_by(turns.c.created.desc(),turns.c.id.desc()).limit(100)).mappings().all())]
    def erase(self,user,cid):
        with self.engine.begin() as c: return c.execute(delete(conversations).where(conversations.c.user_id==user,conversations.c.id==cid)).rowcount
    def get_request(self,user,rid):
        with self.engine.connect() as c:
            r=c.execute(turn_query().where(turns.c.user_id==user,turns.c.request_id==rid)).mappings().first(); return dict(r) if r else None
    def consume_quota(self,user,daily):
        with self.engine.begin() as c:
            # Lock user row before the quota read, including SQLite's single writer.
            c.execute(update(users).where(users.c.id==user).values(username=users.c.username))
            c.execute(delete(usage).where(usage.c.user_id==user,usage.c.created<time.time()-86400))
            count=c.scalar(select(func.count()).select_from(usage).where(usage.c.user_id==user))
            if count>=daily: raise ValueError('daily turn quota exceeded')
            c.execute(insert(usage).values(id=uid(),user_id=user,created=time.time()))
    def reserve(self,user,cid,rid,text,source):
        with self.engine.begin() as c:
            r=dict(id=uid(),conversation_id=cid,user_id=user,request_id=rid,text=text,source=source,status='processing',created=time.time())
            c.execute(insert(turns).values(**r))
            return r['id']
    def finish(self,tid,user,values,escalate=False):
        values = dict(values)
        telemetry = values.pop('telemetry', None)
        with self.engine.begin() as c:
            changed=c.execute(update(turns).where(turns.c.id==tid,turns.c.user_id==user,turns.c.status=='processing').values(**values)).rowcount
            if changed and telemetry is not None:
                c.execute(insert(turn_telemetry).values(turn_id=tid, **telemetry))
            if changed and escalate: c.execute(insert(escalations).values(id=uid(),turn_id=tid,user_id=user,status='open',created=time.time()))
            r=c.execute(turn_query().where(turns.c.id==tid,turns.c.user_id==user)).mappings().first()
            return dict(r) if r else None
    def metrics(self,user):
        with self.engine.connect() as c:
            rows=[dict(r) for r in c.execute(turn_query().where(turns.c.user_id==user).order_by(turns.c.created.desc()).limit(1000)).mappings()]
            esc=c.scalar(select(func.count()).select_from(escalations).where(escalations.c.user_id==user,escalations.c.status=='open'))
        good=[r for r in rows if r['status']=='complete']; times=sorted(r['total_ms'] for r in good)
        import math
        return dict(turns=len(rows),complete=len(good),failed=sum(r['status']=='failed' for r in rows),processing=sum(r['status']=='processing' for r in rows),p50_ms=times[math.ceil(len(times)*.5)-1] if times else None,p95_ms=times[math.ceil(len(times)*.95)-1] if times else None,open_escalations=esc,audio_seconds=round(sum(r['audio_seconds'] for r in rows),2),estimated_usd=round(sum(r['estimated_usd'] or 0 for r in rows),6) if rows and all(r['estimated_usd'] is not None for r in rows) else None,window='latest 1000 turns')
    def tickets(self,user):
        with self.engine.connect() as c: return [dict(r) for r in c.execute(select(escalations).where(escalations.c.user_id==user).order_by(escalations.c.created.desc()).limit(100)).mappings()]
    def close_ticket(self,user,tid):
        with self.engine.begin() as c: return c.execute(update(escalations).where(escalations.c.id==tid,escalations.c.user_id==user).values(status='closed')).rowcount
