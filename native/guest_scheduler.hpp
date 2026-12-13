#pragma once
#include <array>
#include <cstdint>
#include <limits>
#include "guest_kernel.hpp"

// Cooperative, deterministic guest scheduler; not a host thread scheduler.
// One callback invocation represents one guest instruction/step, not a nanosecond.
namespace fusion_guest {
class GuestScheduler {
public:
    static constexpr unsigned capacity=8, max_wait=64;
    enum class Status { free, ready, running, sleeping, waiting, exited, faulted, created };
    enum class Action { next, yield, sleep, wait, exit, fault };
    enum class Outcome { complete, budget, deadlock, fault };
    struct Context {
        std::array<uint64_t,31> r{};
        uint64_t pc=0,sp=0;
        uint8_t nzcv=0;
    };
    struct Step {
        Action action=Action::next;
        uint64_t ticks=0;
        // Snapshot supplied by the guest-memory boundary, never a host pointer.
        std::array<uint32_t,max_wait> handles{};
        unsigned count=0;
    };
    struct Thread {
        uint64_t id=0;
        Context ctx{};
        Status status=Status::free;
        uint64_t deadline=0;
        bool forever=false;
        std::array<uint32_t,max_wait> handles{};
        unsigned count=0;
    };
private:
    std::array<Thread,capacity> threads_{};
    uint64_t next_id_=1, tick_=0;
    unsigned cursor_=0;
    static uint64_t plus(uint64_t a,uint64_t b) {
        return b>UINT64_MAX-a?UINT64_MAX:a+b;
    }
    static uint32_t poll(FusionKernel& k,const Thread& t,uint64_t& index) {
        uint8_t bytes[max_wait*4]{};
        for(unsigned i=0;i<t.count;++i)
            for(unsigned j=0;j<4;++j)bytes[i*4+j]=uint8_t(t.handles[i]>>(8*j));
        return k.poll(bytes,sizeof(bytes),0,t.count,index);
    }
    void wake(FusionKernel& k) {
        for(auto& t:threads_) {
            if(t.status==Status::sleeping && tick_>=t.deadline)t.status=Status::ready;
            if(t.status!=Status::waiting)continue;
            uint64_t index=0;
            uint32_t result=poll(k,t,index);
            if(result==FusionKernel::timed_out && (t.forever || tick_<t.deadline))continue;
            t.ctx.r[0]=result;
            if(result==0)t.ctx.r[1]=index;
            t.status=Status::ready;
        }
    }
public:
    uint64_t now() const {return tick_;}
    const Thread* find(uint64_t id) const {
        if(!id)return nullptr;
        for(const auto& t:threads_)if(t.id==id)return &t;
        return nullptr;
    }
    // Context setup/stack address validation belongs to the caller's VM.
    // Preserve existing immediately-ready creation; callers modeling a guest
    // CreateThread/StartThread pair explicitly request deferred creation.
    uint64_t create(const Context& c, bool start_immediately=true) {
        if(next_id_==UINT64_MAX)return 0;
        for(auto& t:threads_)if(t.status==Status::free) {
            t=Thread{};t.id=next_id_++;t.ctx=c;
            t.status=start_immediately?Status::ready:Status::created;
            return t.id;
        }
        return 0;
    }
    bool start(uint64_t id) {
        if(!id)return false;
        for(auto& t:threads_)if(t.id==id && t.status==Status::created) {
            t.status=Status::ready;return true;
        }
        return false;
    }
    // Closing the last reference before StartThread releases the slot without
    // invoking guest code. This subset does not model multiple handle refs.
    bool close_unstarted(uint64_t id) {
        if(!id)return false;
        for(auto& t:threads_)if(t.id==id && t.status==Status::created) {
            t=Thread{};return true;
        }
        return false;
    }
    bool reap(uint64_t id) {
        for(auto& t:threads_)if(t.id==id && (t.status==Status::exited||t.status==Status::faulted)) {
            t=Thread{};return true;
        }
        return false;
    }
    // Stepper receives only context; it must validate guest memory and code itself.
    // Event signals may be issued against the same kernel by the stepper.
    template<class Stepper> Outcome run(FusionKernel& k,uint64_t budget,Stepper stepper) {
        while(true) {
            wake(k);
            unsigned selected=capacity;
            bool live=false;
            uint64_t earliest=UINT64_MAX;
            bool finite=false;
            for(unsigned n=0;n<capacity;++n) {
                unsigned i=(cursor_+n)%capacity;
                const auto& t=threads_[i];
                if(t.status==Status::faulted)return Outcome::fault;
                if(t.status==Status::ready && selected==capacity)selected=i;
                if(t.status==Status::ready||t.status==Status::waiting||t.status==Status::sleeping||t.status==Status::created)live=true;
                if(t.status==Status::sleeping || (t.status==Status::waiting&&!t.forever)) {
                    finite=true;if(t.deadline<earliest)earliest=t.deadline;
                }
            }
            if(!live)return Outcome::complete;
            if(!budget)return Outcome::budget;
            if(selected==capacity) {
                // A created thread is not runnable. An external start/close
                // can make progress possible on a subsequent run.
                if(!finite)return Outcome::deadlock;
                // No runnable threads: jump virtual time, never sleep the host.
                tick_=earliest;continue;
            }
            if(tick_==UINT64_MAX)return Outcome::budget;
            auto& t=threads_[selected];
            t.status=Status::running;
            Step s{};
            try {s=stepper(t.ctx,t.id);}catch(...) {t.status=Status::faulted;throw;}
            --budget;++tick_;cursor_=(selected+1)%capacity;
            switch(s.action) {
            case Action::next: case Action::yield:t.status=Status::ready;break;
            case Action::sleep:t.deadline=plus(tick_,s.ticks);t.status=Status::sleeping;break;
            case Action::wait:
                if(s.count>max_wait){t.ctx.r[0]=FusionKernel::invalid_size;t.status=Status::ready;break;}
                t.count=s.count;t.handles=s.handles;t.forever=s.ticks==UINT64_MAX;
                t.deadline=plus(tick_,s.ticks);t.status=Status::waiting;break;
            case Action::exit:t.status=Status::exited;break;
            case Action::fault:t.status=Status::faulted;return Outcome::fault;
            default:t.status=Status::faulted;return Outcome::fault;
            }
        }
    }
};
}
