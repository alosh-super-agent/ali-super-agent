# ENG-1: Task and approval baseline

<p dir="rtl" lang="ar">فحصنا إنشاء مهمة من المحادثة، وفحصنا دورة الموافقة والتنفيذ بشكل منفصل. ما اعتبرنا المسارين مسارًا واحدًا، وما أضفنا واجهة أو غيّرنا سلوك التشغيل.</p>

**Source inspected:** the [unified-assistant review snapshot](https://github.com/aliwakkaf103-collab/unified-assistant/commit/0a38f77786bf897f14daa52a668a381724b14a42). This note describes that source. The coordination repository does not contain the executable test base.

## Internal boundaries

| Boundary | Responsibility | What it does not prove |
| --- | --- | --- |
| Conversation → task | A linked conversation can create a runnable task. A task has its own identity and lifecycle. | A chat confirmation is not a durable task approval or an external execution receipt. |
| Task API → approval | Request deduplication and the approval decision are separate controls. The worker can wait for a recorded decision before proceeding. | A repeated create request does not prove an external operation ran once. A recorded approval is not confirmation of delivery. |
| Planner → worker → tool gateway | The worker runs the plan and records results. The gateway separately checks whether a requested tool call is allowed. | A specialist recommendation or planned step is not approval to act. Worker ownership of a result does not establish the provider's outcome. |
| Memory → planner | Memory and retrieved material are context. Updating memory is a separate operation. | A remembered instruction or retrieved document does not prove approval for the current external action. |
| Worker → result | A stored result records local completion. Conversation display and external delivery are separate outcomes. | An item visible in a chat is not a provider receipt, and a stored result is not an origin-thread delivery guarantee. |

## Synthetic evidence

Two new inspection tests were run locally, with SQLite, synthetic accounts and inert model, tool and transport boundaries. One tested linked-chat task creation. The other independently tested the approval-required lifecycle through the Tasks API. In that fixture:

- Replaying the same create request returned the same task.
- Two pre-approval polls left one pending approval and made zero tool or model calls. Recording the approval itself ran no tools.
- The next worker pass ran three planned steps and recorded one summary and one completion. A later poll did no work for the completed task.

Across eight selected local test modules, **58 tests passed**. This is not proof of a single chat-to-approval workflow, crash-safe external execution, real delivery, or production behavior. No runtime or tests are included in this coordination PR.

## Next proof to design

Before choosing a new interface, agree on how a task retains its originating context, what a person approves, and where the result belongs. Then test one synthetic action through pause, resume and interruption. If the outcome is uncertain, record that uncertainty rather than assuming success or automatically repeating the action. Do not extend that proof to other tools without separately testing their receipt behavior.
