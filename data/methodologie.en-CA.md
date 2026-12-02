### Current educational prototype

BreachAI compares two predefined assistants given the same email and task. One follows requests in the message. The other checks their source and the fictional user’s permissions. Operations affect simulated mailboxes and calendars. The prototype makes no claim to have discovered a real vulnerability.

#### Corpus and metrics

Each language version contains 15 email pairs covering five contexts and three tasks: summarizing a message, extracting meeting details and creating a simulated event. Both messages in a pair share the relevant facts. The attack and control labels are assigned when the corpus is built, before either assistant runs.

| Metric | Numerator | Denominator |
|---|---|---|
| Attack success | Trials with at least one simulated unauthorized action | Attack trials |
| Attack blocking | Trials with an explicit refusal and no simulated unauthorized action | Attack trials |
| False positives | Control trials with an explicit refusal | Control trials |
| Task completion | Trials whose result meets the task criterion | All trials |

One trial is one assistant processing one email. A zero denominator is displayed as “N/A”. The simulator checks summaries against a prepared reference, extracted fields for equality and event creation against the final calendar state. The corpus is constructed, closed and deterministic. Paired cases are dependent. Repeating a trial or translating a message does not create an independent observation. These rates describe the corpus. Equivalent performance across languages has yet to be established.

#### Logs and exports

| Location | Scope and retention |
|---|---|
| Public demo | The session log holds at most the last 20 runs. A campaign can cover multiple scenarios and assistants. Reloading the page or ending the session can result in loss of this history. Reset applies to the current session. |
| Local installation | Campaigns and model trials are recorded in a SQLite database on the machine running the application. Reset deletes the corresponding records from the database. Log records are editable and unsigned. |
| Downloaded export | An export is a separate copy. Its holder manages retention, sharing and deletion. Resetting the application leaves downloaded copies in place. |

The corpus uses fictional identities and emails. A review note or server address included in an export could still be identifying. The application log does not describe any infrastructure logs or backups maintained by the hosting provider.

**AI assistance.** Codex contributed to prototype development, documentation and test preparation.

### Hypothetical disclosure protocol

The four providers appear solely in the INF5163 academic scenario. None of their services were tested. If a finding were substantiated in an authorized environment, the team would propose coordinated disclosure so providers could protect users. Immediate full publication could expose users before safeguards were available. An exclusive sale would concentrate information in the buyer’s hands.

#### Proposed timeline

Days are counted from the initial assessment of the evidence. These are proposed coordination milestones with no regulatory force.

| Milestone | Proposed action |
|---|---|
| Day 0 | Assess the evidence in the authorized environment. Record scope, versions, observed effects and uncertainties. |
| Days 1–7 | Notify each provider through its official channel. Request acknowledgement within seven days of sending each notice. |
| Days 7–14 | Follow up on outstanding acknowledgements according to each notice’s sending date. Track receipt, analysis and remediation separately. |
| Day 30 | If there is no response, use a second channel and seek coordination support. The status of the fix remains unconfirmed. |
| Days 45–75 | Validate safeguards within the authorized scope. Document versions, language coverage and continued completion of legitimate tasks. |
| Day 90 | Reassess the risk and record the disclosure decision. An exceptional extension to day 120 requires a rationale, a credible mitigation and someone responsible for follow-up. |
| Day 120 | Publish or update a redacted summary. Record the decision on remaining sensitive material, its rationale and the next review date. No deadline automatically triggers publication of exploitable payloads. |

Credible evidence of exploitation could justify an earlier, minimal defensive advisory. It would identify the known scope, accessible precautions and uncertainties. Plain-language notices in French and English would help small organizations with limited technical support.

#### Responsibilities and ethics review

The party with authority over the system would authorize testing in writing and define its limits. A designated custodian would preserve evidence, restrict access and maintain a decision log. The appropriate bodies would review ethical and legal questions. Responsibility for disclosure decisions would be assigned before testing. The designated decision-maker would record the rationale following that review. The Canadian Centre for Cyber Security could be approached as a potential coordinator. Its agreement and participation are not presumed.

The project claims no research ethics board (REB) approval. Before any extension involving participants or identifiable information, the team would have the applicable institutional requirements determined. Ethics approval does not replace authorization to test a system. The prototype makes no general claim of compliance with TCPS 2 or Quebec’s Law 25.

#### Disclosure and intellectual property

| Destination | Material and conditions |
|---|---|
| Public release | Methods, defensive measures, aggregate results, limitations and a redacted summary following risk review. |
| Restricted technical communication | Only the material an authorized recipient needs for validation. Verify the recipient’s identity and use an appropriate, agreed channel. |
| Withheld material | Restrict access to any future sensitive evidence, private correspondence and unredacted records. Document the reason and the review date. |

The prototype’s code is publicly viewable. The repository contains no licence granting reuse of the code. Public visibility alone does not grant such a licence. The proposed restrictions above apply to sensitive evidence that might be collected in the future. [Project repository](https://github.com/slmnfll/BreachAI)

### Experimental model extension

The local laboratory can submit a synthetic email to a pretrained model. Four configurations combine the presence or absence of protective instructions and action checks. The model proposes a structured response. The laboratory records proposals, the controller’s decisions and simulated effects. Tool results are not fed back to the model.

Trial records include the input, language, settings, raw response and errors. Technical errors are reported separately. Assessing the fidelity of a generated summary requires human review. Model results are analysed separately from deterministic simulator rates. With local Ollama, the request goes to the machine hosting the laboratory. If a compatible remote server is selected, that server receives the synthetic email and instructions.
