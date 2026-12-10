# Phase 8 — State questions

**Pattern / focus:** State.

## A. Pattern

1. State the intent of the State pattern in plain language. What problem appears when lifecycle is modelled as boolean flags and scattered `if` guards?

> [!NOTE]
> **Your answer**
>
> The State pattern lets an object change its behavior when its internal state changes, making it act like a different class. When you use boolean flags and scattered if checks (like if is_running and not is_fault), the code quickly gets messy. It is easy to miss a check, leading to illegal states like an actuator being both active and broken at the same time.

2. Name the participants (**context**, **state interface**, **concrete states**, **client**). How does a successful command lead to a **transition**, and where do **guards** live?

> [!NOTE]
> **Your answer**
>
> The participants are the Context (Actuator), the State Interface (ActuatorState), the Concrete States (IdleState, RunningState, ErrorState), and the Client (the API route or service). When a command is called, the context forwards it to the active state object. If the action is valid, the current state executes the logic and triggers a transition to a new state in the context. Validation rules and guards live inside the concrete state methods.

3. What is `allowed_commands` (or equivalent) for? Why is exposing “what can I do **now**?” better than letting the UI guess from a raw state string?

> [!NOTE]
> **Your answer**
>
> allowed_commands is a list of valid actions (like ["start", "maintenance"]) available in the current state. Exposing this is better than letting the UI guess because the backend remains the single source of truth for business logic. If you add or rename a state later, the UI automatically knows which buttons to show or disable without needing frontend code changes.

## B. This phase of the application

4. Which actuator states did you implement (for example idle, running, error)? Sketch the **legal** transitions (which command or event moves idle → running, running → idle, into error, and out of error).

> [!NOTE]
> **Your answer**
>
> I implemented three states for greenhouse actuators (like ventilation fans or irrigation pumps): Idle, Running, and Error.
>
> Idle → Running: triggered by the start command.
>
> Running → Idle: triggered by the stop command.
>
> Idle / Running → Error: triggered by a fault event or hardware sensor failure.
>
> Error → Idle: triggered by the reset command after fixing the issue.

5. Why is actuator state stored in `actuator_states` (or equivalent) rather than only in process memory? What must still be true after you restart the backend?

> [!NOTE]
> **Your answer**
>
> The actuator state is saved in the PostgreSQL database so the system remembers device status across server restarts or crashes. If the backend restarts while a heater is Running or a pump is in Error, the system must load that exact state from the database on startup rather than defaulting back to Idle.

6. An **illegal** transition must raise a domain error and **must not** update the database. Why? Which HTTP status is reasonable for that case (400 or 409), and why should the rule live in the domain rather than in React?

> [!NOTE]
> **Your answer**
>
> Raising a domain error prevents saving bad data into the database, preserving system integrity. Returning 409 Conflict (or 400 Bad Request) is appropriate because the requested action conflicts with the device's current state. This rule must live in the backend domain layer so that all clients (React UI, API calls, automated scripts) are forced to follow the exact same business rules.

7. Device JSON gains `state` and `allowed_commands`. How does the dashboard use those fields (badges, disable illegal buttons)? How does this prepare **Phase 10 Command**?

> [!NOTE]
> **Your answer**
>
> The React dashboard reads state to display status badges (e.g., green for running, red for error) and uses allowed_commands to enable or disable control buttons. This sets up Phase 10 (Command) by decoupling button clicks from hardcoded logic—the UI simply dispatches commands from the list of allowed actions provided by the backend.

## C. Compare, contrast, and scenarios

8. Contrast State with **Strategy**. Both look like “context delegates to an object.” Who typically **changes** the active object, and is the variation a **lifecycle** or a **selectable policy**? Give a greenhouse example of each (this phase vs Phase 6).

> [!NOTE]
> **Your answer**
>
> In State, the active object changes automatically as part of a lifecycle driven by events. In Strategy, the client explicitly chooses a policy that usually stays set for a task.
>
> State example (Phase 8): An irrigation pump transitioning from Idle to Running when switched on.
>
> Strategy example (Phase 6): Selecting an algorithm policy (like ThresholdStrategy vs. PIDControlStrategy) for climate control.

9. Contrast State with a pile of booleans (`is_running`, `is_fault`, `is_maintenance`). Why do illegal combinations of flags appear, and how do explicit state objects (or a transition table) prevent that?

> [!NOTE]
> **Your answer**
>
> Using multiple booleans easily creates impossible flag combinations, like is_running=True and is_fault=True at the same time if a developer forgets to clear a flag. Explicit state objects eliminate this because the device can only reside in exactly one state object at a time, enforcing clean, valid transitions.

10. A classmate puts HTTP status mapping or SQLAlchemy commits **inside** a concrete state class. Another state mutates a flag directly and skips `transition` / `set_state`. Explain why each is a trap.

> [!NOTE]
> **Your answer**
>
> Putting HTTP or DB commits in state classes: Mixes database persistence and web routing into core domain logic, making the code hard to test and reuse outside API endpoints.
>
> Mutating flags directly: Bypasses state transitions, breaking encapsulation and missing important side effects (like updating allowed_commands or recording transition history in the database).
