#include "guest_scheduler.hpp"
#include <cassert>
#include <vector>
#include <stdexcept>
using S=fusion_guest::GuestScheduler;
using A=S::Action;
using O=S::Outcome;
static S::Step action(A a,uint64_t ticks=0){S::Step s;s.action=a;s.ticks=ticks;return s;}
static S::Step wait(uint32_t h,uint64_t ticks){auto s=action(A::wait,ticks);s.handles[0]=h;s.count=1;return s;}
int main(){
    FusionKernel k;
    {S s;auto a=s.create({}),b=s.create({});std::vector<uint64_t> order;
     auto step=[&](S::Context& c,uint64_t id){order.push_back(id);return action(++c.pc==2?A::exit:A::next);};
     assert(s.run(k,2,step)==O::budget);assert(s.run(k,2,step)==O::complete);
     assert((order==std::vector<uint64_t>{a,b,a,b}));assert(s.now()==4);assert(s.reap(a));assert(s.create({})>b);}
    {S s;uint64_t w=0,r=0;assert(k.create(w,r)==0);auto a=s.create({});auto b=s.create({});
     auto step=[&](S::Context& c,uint64_t id){if(id==a){if(!c.pc++){return wait(uint32_t(r),UINT64_MAX);}assert(c.r[0]==0&&c.r[1]==0);return action(A::exit);}assert(id==b);assert(k.signal(uint32_t(w))==0);return action(A::exit);};
     assert(s.run(k,5,step)==O::complete);assert(k.close(uint32_t(w))==0);assert(k.close(uint32_t(r))==0);}
    {S s;uint64_t w=0,r=0;assert(k.create(w,r)==0);s.create({});
     auto step=[&](S::Context& c,uint64_t){if(!c.pc++)return wait(uint32_t(r),10);assert(c.r[0]==k.timed_out);return action(A::exit);};
     assert(s.run(k,3,step)==O::complete);assert(s.now()==12);assert(k.close(uint32_t(w))==0);assert(k.close(uint32_t(r))==0);}
    {S s;s.create({});auto step=[](S::Context& c,uint64_t){return action(c.pc++?A::exit:A::sleep,5);};assert(s.run(k,2,step)==O::complete);assert(s.now()==7);}
    {S s;uint64_t w=0,r=0;assert(k.create(w,r)==0);s.create({});auto step=[&](S::Context& c,uint64_t){if(!c.pc++)return wait(uint32_t(r),UINT64_MAX);assert(c.r[0]==k.invalid_handle);return action(A::exit);};
     assert(s.run(k,2,step)==O::deadlock);assert(k.close(uint32_t(r))==0);assert(s.run(k,1,step)==O::complete);assert(k.close(uint32_t(w))==0);}
    {S s;auto a=s.create({});assert(s.run(k,1,[](S::Context&,uint64_t){return action(A::fault);})==O::fault);assert(s.find(a)->status==S::Status::faulted);assert(s.reap(a));}
    {S s;for(unsigned i=0;i<S::capacity;++i)assert(s.create({}));assert(!s.create({}));assert(!s.reap(1));assert(s.run(k,0,[](S::Context&,uint64_t){return action(A::exit);})==O::budget);}
    {S s;s.create({});auto step=[&](S::Context& c,uint64_t){if(!c.pc++){auto q=action(A::wait);q.count=65;return q;}assert(c.r[0]==k.invalid_size);return action(A::exit);};assert(s.run(k,2,step)==O::complete);}
    {S s;auto id=s.create({});try{s.run(k,1,[](S::Context&,uint64_t)->S::Step{throw std::runtime_error("fixture");});assert(false);}catch(const std::runtime_error&){}assert(s.find(id)->status==S::Status::faulted);}
    {S s;s.create({});auto step=[](S::Context& c,uint64_t){return action(c.pc++?A::exit:A::sleep,UINT64_MAX);};assert(s.run(k,3,step)==O::budget);assert(s.now()==UINT64_MAX);}
    // Dormant threads must never execute; start preserves the context and id.
    {S s;S::Context initial{};initial.pc=123;auto id=s.create(initial,false);unsigned calls=0;
     auto step=[&](S::Context& c,uint64_t actual){++calls;assert(actual==id&&c.pc==123);return action(A::exit);};
     assert(s.find(id)->status==S::Status::created);assert(!s.reap(id));assert(!s.start(0));assert(!s.close_unstarted(0));
     assert(s.run(k,9,step)==O::deadlock);assert(calls==0&&s.now()==0);
     assert(s.start(id));assert(!s.start(id));assert(!s.close_unstarted(id));
     assert(s.run(k,1,step)==O::complete);assert(calls==1);assert(s.reap(id));assert(!s.start(id));}
    // Repeated create/close never consumes a slot permanently or reuses an id.
    {S s;uint64_t last=0;
     for(unsigned i=0;i<10000;++i){auto id=s.create({},false);assert(id>last);last=id;assert(s.close_unstarted(id));assert(!s.find(id));assert(!s.close_unstarted(id));}
     std::array<uint64_t,S::capacity> ids{};
     for(auto& id:ids){id=s.create({},false);assert(id>last);last=id;}
     assert(!s.create({},false));assert(s.close_unstarted(ids[0]));assert(s.create({},false)>last);}
    // Another guest thread can start a deferred thread; only then is it run.
    {S s;auto child=s.create({},false);auto parent=s.create({});std::vector<uint64_t> order;
     auto step=[&](S::Context&,uint64_t id){order.push_back(id);if(id==parent)assert(s.start(child));return action(A::exit);};
     assert(s.run(k,2,step)==O::complete);assert((order==std::vector<uint64_t>{parent,child}));}
    // A finite timer must still advance when a separate thread is dormant.
    {S s;auto dormant=s.create({},false);auto active=s.create({});
     auto step=[&](S::Context& c,uint64_t id){assert(id==active);return action(c.pc++?A::exit:A::sleep,5);};
     assert(s.run(k,3,step)==O::deadlock);assert(s.now()==7);
     assert(s.close_unstarted(dormant));assert(s.run(k,1,step)==O::complete);}
}
