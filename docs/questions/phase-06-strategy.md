# Phase 6 — Strategy questions

**Pattern / focus:** Strategy.

## A. Pattern

1. State the intent of Strategy in plain language. How does the **context** use a strategy, and why must “choose which algorithm” stay separate from “run the algorithm”?

> [!NOTE]
> **Your answer**
>
> Strategy lets you swap out different rules or algorithms (like watering policies) without changing the main code. Keeping "choosing" separate from "running" means the system can pick how to make a decision independently, while the context simply executes whatever rule is currently selected without knowing its internal details.

2. Name the participants (**strategy**, **concrete strategies**, **context**, **client**). What goes wrong when all policies live as `if/elif` inside the context (or inside an HTTP router)?

> [!NOTE]
> **Your answer**
>
> The participants are the Strategy (interface), Concrete Strategies (like conservative and aggressive policies), Context (holds the data), and Client (triggers the evaluation). Putting everything in if/elif blocks creates bloated, messy code that is hard to maintain and violates the rule of open-closed design every time you want to add a new policy.

3. When should you use Strategy, and when should you skip it (one algorithm only; or the variation is a **lifecycle mode** rather than a chosen policy)?

> [!NOTE]
> **Your answer**
>
> Use Strategy when you have multiple interchangeable ways to solve the same problem and need to switch between them easily. Skip it if you only have one way to do it, or if the variation is just a standard object lifecycle state rather than a configurable policy choice.

## B. This phase of the application

4. In this lab, what does a strategy’s `decide(context)` return (action + reason)? Give a concrete difference you implemented (or were required to implement) between **conservative** and **aggressive** on the **same** moisture reading and zone thresholds.

> [!NOTE]
> **Your answer**
>
> It returns an action (like irrigate or wait) along with a text reason. For the same moisture reading, a conservative strategy might recommend waiting because moisture is still acceptable, while an aggressive strategy might recommend irrigating immediately to keep moisture levels strictly high.

5. Where do the numbers in `LocationAutomationContext` (or your equivalent) come from? Latest moisture may already be in `sensor_readings` from a manual read, the simulation sampler, or MQTT translation — why does this phase not add a scheduler or a broker? Why must strategies receive a plain context object, not SQLAlchemy rows or FastAPI types? Why are thresholds read from **zones**, not hardcoded in the strategy class?

> [!NOTE]
> **Your answer**
>
> The numbers come from sensor readings collected via manual reads, simulation, or MQTT. This phase skips schedulers and brokers to keep the focus purely on evaluating rules on-demand. Strategies take a plain context object (not database rows or web types) to stay independent of frameworks and databases, making them easy to test. Thresholds come from zones because different areas have different needs, so hardcoding them would make the strategy rigid.

6. The active `strategy_key` is **persisted** per `location_id` (for example in `automation_rules`). Why must `POST .../automation/evaluate` use the **saved** key rather than a key the client sends only in that request? What happens on the next evaluate after the operator changes strategy but moisture stays the same?

> [!NOTE]
> **Your answer**
>
> Using the saved key ensures the system follows the operator's permanent preference rather than trusting a temporary client input. When the strategy changes, the next evaluation will use the new policy's logic on the same moisture data, potentially giving a completely different recommendation.

7. Strategy **recommends** (irrigate / wait). It should not itself start a pump. Why keep **decide** separate from **execute**? Which later pattern is meant to carry out the action?

> [!NOTE]
> **Your answer**
>
> Deciding only recommends an action, whereas executing triggers real hardware. Keeping them separate prevents decision logic from accidentally messing with physical devices. A later pattern like the Command pattern is typically used to safely carry out the actual action.

## C. Compare, contrast, and scenarios

8. Contrast Strategy with **State** (Phase 8). Both delegate to an object with the same shape. Who typically **changes** the active object, and is the variation a **policy** or a **lifecycle**?

> [!NOTE]
> **Your answer**
>
> In Strategy, an operator or client chooses the policy. In State, the object changes its own state automatically based on internal conditions. Strategy deals with a chosen policy, while State deals with a lifecycle stage.

9. Contrast Strategy with **Adapter** (Phase 5) and with **Builder** (Phase 4). Which one translates a foreign API, which one assembles a valid aggregate, and which one swaps an algorithm?

> [!NOTE]
> **Your answer**
>
> Adapter translates a foreign API. Builder assembles a valid aggregate object. Strategy swaps an algorithm or policy.

10. A classmate writes one “mega-strategy” that still contains `if conservative` / `if aggressive` inside a single class. Another strategy class calls the actuator adapter to water immediately. Explain why each is a trap.

> [!NOTE]
> **Your answer**
>
> A mega-strategy with if/elif defeats the purpose of the pattern by keeping messy conditional code inside a single class. A strategy calling the actuator directly mixes decision-making with physical side-effects, making the code hard to test and breaking separation of concerns.
