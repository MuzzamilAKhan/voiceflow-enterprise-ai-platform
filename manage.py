import argparse,getpass
from voiceflow.config import Settings
from voiceflow.store import Store
from sqlalchemy.exc import IntegrityError
p=argparse.ArgumentParser(); p.add_argument('command',choices=['create-user']); p.add_argument('username'); args=p.parse_args()
a=getpass.getpass('Password (12+ characters): '); b=getpass.getpass('Confirm: ')
if a!=b: raise SystemExit('Passwords do not match')
try: Store(Settings.from_env().database_url).create_user(args.username,a)
except (ValueError,IntegrityError): raise SystemExit('Invalid username/password length or username already exists')
print('User created. Sign in with your chosen credentials.')
