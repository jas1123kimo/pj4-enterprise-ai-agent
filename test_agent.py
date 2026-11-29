import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from agent import Agent, LimitError, Store, TOOLS, dispatch


class Item(SimpleNamespace):
    def model_dump(self,**kwargs):
        return vars(self)


def call(name,args,ident):
    return Item(type='function_call',name=name,arguments=json.dumps(args),call_id=ident)


def response(*items,text='',status='completed'):
    return SimpleNamespace(output=list(items),output_text=text,status=status,usage=SimpleNamespace(input_tokens=42))


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'state.sqlite3'
        self.store=Store(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def count_tickets(self):
        with sqlite3.connect(self.path) as db:
            return db.execute('SELECT count(*) FROM tickets').fetchone()[0]

    def proposal(self):
        return self.store.propose('s','key','Timing check','Review WNS/TNS')

    def test_pending_not_executed(self):
        p=self.proposal()
        self.assertEqual(p['status'],'pending')
        self.assertEqual(self.count_tickets(),0)

    def test_approval_is_durable_and_idempotent(self):
        p=self.proposal()
        result=self.store.decide('s',p['id'],True)
        self.assertEqual(Store(self.path).decide('s',p['id'],True),result)
        self.assertEqual(self.count_tickets(),1)
        self.assertEqual([e['event'] for e in self.store.events('s')],['proposed','approved'])

    def test_rejection(self):
        p=self.proposal()
        self.assertEqual(self.store.decide('s',p['id'],False)['status'],'rejected')
        with self.assertRaises(ValueError): self.store.decide('s',p['id'],True)
        self.assertEqual(self.count_tickets(),0)

    def test_session_isolation(self):
        p=self.proposal()
        with self.assertRaises(ValueError): self.store.decide('other',p['id'],True)
        self.assertEqual(self.store.pending('other'),[])

    def test_propose_idempotency(self):
        self.assertEqual(self.proposal(),self.proposal())
        with self.assertRaises(ValueError): self.store.propose('s','key','different','details')

    def test_no_model_approval(self):
        self.assertNotIn('approve',[t['name'] for t in TOOLS])
        self.assertIn('error',json.loads(dispatch(self.store,'s','x','approve','{}')))
        self.assertIn('error',json.loads(dispatch(self.store,'s','x','propose_ticket','{"title": 1}')))

    def test_multi_step(self):
        client=Mock()
        client.responses.create.side_effect=[response(call('lookup_runbook',{'topic':'timing'},'c1')),
            response(call('propose_ticket',{'title':'Timing check','details':'Review WNS/TNS'},'c2')),
            response(text='Pending operator approval')]
        a=Agent(self.store,client,'mock')
        self.assertEqual(a.ask('s','Investigate timing and draft ticket'),'Pending operator approval')
        self.assertEqual(a.input_tokens,[42,42,42])
        self.assertEqual(len(self.store.pending('s')),1)
        self.assertEqual(self.count_tickets(),0)
        inputs=client.responses.create.call_args.kwargs['input']
        self.assertEqual([i['call_id'] for i in inputs if i.get('type')=='function_call_output'],['c1','c2'])
        self.assertEqual(len(Store(self.path).history('s')),1)

    def test_limits(self):
        client=Mock()
        with self.assertRaises(LimitError): Agent(self.store,client,'mock',budget=1).ask('s','hello')
        client.responses.create.assert_not_called()
        client.responses.create.return_value=response(call('lookup_runbook',{'topic':'timing'},'c1'))
        with self.assertRaises(LimitError): Agent(self.store,client,'mock',rounds=1).ask('s','hello')
        self.assertEqual(self.store.history('s'),[])


if __name__=='__main__': unittest.main()
