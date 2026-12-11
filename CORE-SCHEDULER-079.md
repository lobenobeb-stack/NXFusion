# Independent cooperative scheduler (v0.79)

This patch adds an original bounded C++17 guest scheduling component to `native/guest_scheduler.hpp`, alongside the guest memory/page manager and event kernel. It keeps the production nxnative and NX2Apple build routes unchanged. It does not replace the AOT execution loop yet.

- Eight guest context slots with separate integer registers, PC, SP and flags; monotonically assigned IDs and explicit reaping of terminated slots.
- One step per runnable context in round-robin order; bounded execution budgets and virtual ticks, not host threads or real-time nanoseconds.
- Cooperative sleep and bounded/indefinite event waits using the existing FusionKernel event handles. A caller must validate and snapshot the guest handle array before submitting a wait. Closed/invalid handles are reported by the event model, never dereferenced as host pointers.
- Time jumps only when no thread is ready; idle indefinite waits return deadlock rather than hanging. Faults and tick overflow do not fabricate success.
- CMake/CTest target `guest_scheduler` runs on the existing native GitHub validation routes. The test has ten scenario groups: round-robin/budget/resume, signal wake, timeout, sleep, deadlock and closed handle, fault/reap, capacity, wait count, thrown exception, and clock saturation.

## Test

From a complete checkout: `cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release`, `cmake --build native-build --config Release`, then `ctest --test-dir native-build -C Release --output-on-failure`.

This is a cooperative scheduler prototype, not a complete Horizon OS scheduler. No guest SVC thread lifecycle, priority scheduling, TLS, locks, condition variables, multi-core scheduling, real-time timing, or commercial game execution is implemented here. The next milestone is to connect the bounded AOT instruction stepper and checked guest-memory interface to the scheduler; thread stacks and guest memory permissions must be validated by the caller. Do not claim performance superiority or new playable game counts based on these synthetic tests.
