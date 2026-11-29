"""Local trusted-operator CLI. No real external ticketing system is contacted."""
import argparse
import json
import os
from agent import Agent, Store


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',default='agent.sqlite3')
    p.add_argument('--session',default='demo')
    commands=p.add_subparsers(dest='command',required=True)
    ask=commands.add_parser('ask'); ask.add_argument('question')
    commands.add_parser('pending'); commands.add_parser('audit')
    for command in ('approve','reject'):
        sub=commands.add_parser(command); sub.add_argument('proposal_id')
    args=p.parse_args(); store=Store(args.db)
    if args.command=='ask':
        from openai import OpenAI
        if not os.getenv('OPENAI_API_KEY'):
            p.error('Set OPENAI_API_KEY securely in the environment')
        agent=Agent(store,OpenAI(timeout=30,max_retries=2),os.getenv('OPENAI_MODEL','gpt-4.1-mini'))
        result={'answer':agent.ask(args.session,args.question),'input_tokens':agent.input_tokens,
                'pending_proposals':store.pending(args.session)}
    elif args.command=='pending':
        result=store.pending(args.session)
    elif args.command=='audit':
        result=store.events(args.session)
    else:
        result=store.decide(args.session,args.proposal_id,args.command=='approve')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
