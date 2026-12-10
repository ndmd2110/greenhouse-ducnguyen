# Phase 9 — Decorator questions

**Pattern / focus:** Decorator.

## A. Pattern

1. State the intent of Decorator in plain language. Why is stacking wrappers a flexible alternative to a combinatorial explosion of subclasses (`LoggingRetryMaxRuntimeActuator`, …)?

> [!NOTE]
> **Your answer**
>
> Decorator adds extra behaviour to an object by wrapping it in another object with the same interface, without changing the original class. With subclasses you’d need a new class for every combination of policies, and that number grows really fast. With wrappers you write each policy once and just stack the ones you need.

2. Name the participants (**component**, **concrete component**, **decorator**, **concrete decorators**). What interface does every decorator present to the caller, and why must that match the wrapped component?

> [!NOTE]
> **Your answer**
>
> The component is ActuatorPort, the concrete component is the real adapter, the decorator is a base wrapper that holds another ActuatorPort, and the concrete decorators are logging and max run-time. Every decorator shows the same ActuatorPort interface to the caller. It has to match so the caller can’t tell the difference and the wrappers can be stacked or swapped freely.

3. **Order matters.** Using logging and retry (or logging and max-run-time) as an example, explain how wrapping A around B can change what you observe compared with wrapping B around A.

> [!NOTE]
> **Your answer**
>
> If logging is outside retry, you get one log entry per logical call. If logging is inside retry, you get one entry for every attempt. With max run-time, if it’s outside logging and blocks the call, logging never runs, but if logging is outside, the blocked attempt still gets logged.

## B. This phase of the application

4. What is `ActuatorPort` here, and which **at least two** decorators did you stack around the real adapter (for example logging and max run-time)? Where is the chain wired (composition root / factory), and why not inside the HTTP router?

> [!NOTE]
> **Your answer**
>
> ActuatorPort is the interface the app uses to send commands to actuators. I wrapped the real adapter with a max run-time decorator and then put a logging decorator around that. The chain is built in the composition root (the factory) when the app starts. It’s not in the router because the router should only handle requests, not decide which policies apply.

5. Max run-time can **short-circuit**: the inner adapter is never called. Why must a blocked attempt still produce a row in `actuator_execution_log` with `success=false` and the policy named in `policy_applied`?

> [!NOTE]
> **Your answer**
>
> Because someone still tried to do something and it was refused. Without a log row it would look like nothing happened, and nobody could tell why the actuator didn’t react. The row shows that it failed and which policy blocked it.

6. How does max run-time know the actuator has been running too long (for example `actuator_states.updated_at` from Phase 8)? Why is that data from **State**, not something the decorator should invent as a second lifecycle?

> [!NOTE]
> **Your answer**
>
> It reads the actuator’s current state and checks actuator_states.updated_at to see how long it has been ON. The State part already owns the lifecycle, so if the decorator kept its own timer there would be two versions of the truth, and they could get out of sync.

7. `GET /api/actuators/executions` feeds the dashboard execution log. Why persist attempts in the database instead of only printing to stdout? What should the UI show after a blocked attempt and a refresh?

> [!NOTE]
> **Your answer**
>
> Stdout disappears on restart and the dashboard can’t read it, but the database keeps the history and the UI can load it. After a blocked attempt and a refresh, the log should show a new row with success = false and the max run-time policy, and the actuator should still be in its old state.

## C. Compare, contrast, and scenarios

8. Contrast Decorator with **Adapter**. Both wrap. One **keeps** the interface and **adds** behaviour; the other **changes** the interface and **translates**. Which is which in this greenhouse (Phase 9 vs Phase 5)?

> [!NOTE]
> **Your answer**
>
> Decorator keeps the interface and adds behaviour, which is Phase 9 with the policy wrappers. Adapter changes the interface and translates, which is Phase 5, where our calls get converted into what the device expects.

9. Contrast Decorator with **inheritance** of combined policies. How does composition let you add or remove a policy without a new subclass for every combination?

> [!NOTE]
> **Your answer**
>
> With inheritance you need a class for every combination. With composition each policy is one small class, and you add or remove it by changing one line in the factory.

10. A classmate’s decorator changes the method signature “a little” (extra required argument, different return type). Another ignores wrap order and cannot explain whether logging runs once per logical call or per inner attempt. Explain why each is a trap.

> [!NOTE]
> **Your answer**
>
> If the signature changes, it’s not an ActuatorPort anymore, so it can’t be stacked or swapped and callers have to know about it. If you ignore the wrap order, you can’t trust the log because you don’t know if it counts calls or attempts, and blocked attempts might be missing.
