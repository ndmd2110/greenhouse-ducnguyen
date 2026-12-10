# Phase 10 — Command questions

**Pattern / focus:** Command.

## A. Pattern

1. State the intent of Command in plain language. What does it mean to **objectify a request**, and what can you do with that object that you cannot do with a bare `actuator.start()` call (queue, audit, undo, history)?

> [!NOTE]
> **Your answer**
>
> The Command pattern turns a request (“start the pump”) into an object that holds everything needed to carry it out: the type, the device, and the payload. Because it’s an object, you can store it, log it, queue it, check it before running, retry it, or undo it later. A bare actuator.start() call just runs once and leaves no record.

2. Name the participants (**command**, **receiver**, **invoker**, **client**). Who creates the command, who triggers `execute()`, and who actually changes actuator/hardware state?

> [!NOTE]
> **Your answer**
>
> Command: StartPumpCommand, StopPumpCommand, SetLightLevelCommand. Each knows what to do in execute().  
> Client: the application service, called from the HTTP handler. It creates the command from the POST body.  
> Invoker: looks up the command class in the registry and triggers execute().  
> Receiver: the decorated actuator port and its adapter. This is what actually changes the device.

3. If a command supports undo, when must it capture the data needed to reverse the action? Why is “capture **before** mutate” critical?

> [!NOTE]
> **Your answer**
>
> The undo data must be captured before execute() changes anything, for example the old state or old light level. After the change, the old value is gone, so there would be nothing to restore.

## B. This phase of the application

4. Which command types did you implement (for example `start_pump`, `stop_pump`, `set_light_level`)? Why does the HTTP handler create a command and pass it to an **invoker** (or application service) instead of calling the actuator adapter from the router?

> [!NOTE]
> **Your answer**
>
> I implemented start_pump, stop_pump, and set_light_level. The router only handles HTTP. Sending every action through a command and invoker means each one goes through the same steps: state check, decorators, state update, and log. If the router called the adapter directly, it would skip those checks and leave no history.

5. Walk through the execute path: (1) consult State / `allowed_commands`, (2) if illegal → **rejected**, (3) if legal → decorated `apply`, update `actuator_states`, log **success** or **failed**. Why must a rejected command **not** change actuator state and **not** reach inner `apply`?

> [!NOTE]
> **Your answer**
>
> The service loads the current state and checks allowed_commands().  
> If the command isn’t allowed, it logs rejected and stops.  
> If it is allowed, it runs the command through the decorated port.  
> If that succeeds, it updates actuator_states (only when the target state differs) and logs success.  
> If the decorator or adapter fails, it logs failed and leaves the state alone.
>
> A rejected command must not reach apply or change state. Otherwise the hardware and the database would disagree, and the state guards would be pointless.

6. Distinguish **`rejected`** vs **`failed`** vs **`success`** in `command_log`. Give one greenhouse example of each. Why is “illegal in this state” not the same as “policy or adapter error after the command was accepted”?

> [!NOTE]
> **Your answer**
>
> rejected: never allowed to run. Example: start_pump while the pump is already running.  
> failed: allowed, but broke during execution. Example: “Max run time exceeded” from the Phase 9 decorator.  
> success: ran and finished. Example: the pump starts and the state becomes running.
>
> “Illegal in this state” is a rule check before anything happens. A failure happens after the command was accepted and tried. Keeping them separate shows whether the user asked for something wrong or the system had a problem.

7. Why is `command_log` a **different** table from Phase 9 `actuator_execution_log`? What concern does each log record (operator intent vs policy/adapter attempt)?

> [!NOTE]
> **Your answer**
>
> command_log records what the operator asked for and the overall outcome, including rejected requests. actuator_execution_log records what the port and decorators actually tried at the adapter level. Rejected commands never reach the port, so they appear only in command_log. One log answers “who asked for what”; the other answers “what did the device layer do.”

## C. Compare, contrast, and scenarios

8. Contrast Command with **Strategy**. Strategy is an interchangeable **algorithm** (decide / quote). Command is a **side-effectful request** with history. How do they cooperate in this app (Phase 6 recommends; Phase 10 executes)?

> [!NOTE]
> **Your answer**
>
> Strategy swaps how to decide or calculate something and has no side effects. Command performs an action and keeps a history. In this app, a Phase 6 strategy might recommend “turn the pump on,” and a Phase 10 command actually does it and logs it.

9. Contrast Command with **State**. Who **triggers** the action, and who **decides whether it is legal**? Why must commands not bypass state guards?

> [!NOTE]
> **Your answer**
>
> The command triggers the action. The State object decides if it’s legal through allowed_commands. If commands skipped the state guard, you could start a pump that’s already running or act on a device in a bad state, and the state machine would mean nothing.

10. The controls UI should disable actions that are not in `allowed_commands`. Why must the **backend** still reject illegal commands even if the UI is correct? What happens if a classmate’s command calls the raw adapter and skips State and Decorator?

> [!NOTE]
> **Your answer**
>
> The UI can be bypassed: someone can call the API directly with curl, a script, or an old browser tab. So the backend must be the real gatekeeper. If a command called the raw adapter, it would skip the state check and the decorators. That would mean no max-run-time limit, no execution log, possibly illegal actions, and an actuator_states table that no longer matches reality.
