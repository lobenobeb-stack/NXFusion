"""Session-only sequential queue. Work closures never enter persistent history."""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Item:
    label: str
    work: Callable

class BuildQueue:
    def __init__(self):
        self.pending=[]
        self.active=None
        self.history=[]
        self.failed=None
    def add(self,label,work):
        if len(self.pending)>=64:raise ValueError('Queue limit is 64 pending builds')
        if not isinstance(label,str) or not label or not callable(work):raise ValueError('Invalid build')
        self.pending.append(Item(label,work))
    def move(self,index,delta):
        target=index+delta
        if delta in (-1,1) and 0<=index<len(self.pending) and 0<=target<len(self.pending):
            self.pending[index],self.pending[target]=self.pending[target],self.pending[index]
    def remove(self,index):
        if 0<=index<len(self.pending):self.pending.pop(index)
    def take(self):
        if self.active is not None or not self.pending:return None
        self.active=self.pending.pop(0)
        return self.active
    def finish(self,success):
        if self.active is None:raise RuntimeError('No active queue job')
        if not success:self.failed=self.active
        self.history.append((self.active.label,'Complete' if success else 'Failed'))
        self.history=self.history[-64:]
        self.active=None

    def retry_failed(self):
        if self.active is not None or self.failed is None or len(self.pending)>=64:return False
        self.pending.insert(0,self.failed)
        self.failed=None
        return True
