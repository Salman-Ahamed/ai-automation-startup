# Pilot Project Template

**Project:** AI Automation Startup  
**Template Version:** 1.0  
**Template Status:** Active  
**Related Process:** [Pilot Project Plan](../05-pilot-project-plan.md)

> Complete this template with the customer before implementation. A pilot is a controlled validation engagement, not automatic approval for unrestricted production use. Confirm scope, access, data handling, responsibilities, success criteria, and commercial terms in writing.

---

## 1. Pilot Overview

| Field | Details |
|---|---|
| Pilot ID | [Unique ID] |
| Client Business | [Business name] |
| Client Contact | [Name and role] |
| Our Project Owner | [Name or role] |
| Pilot Name | [Short name] |
| Start Date | [YYYY-MM-DD] |
| Planned End Date | [YYYY-MM-DD] |
| Status | [Proposed / Approved / In Progress / Paused / Completed / Cancelled] |
| Commercial Model | [Free / Low-Cost / Paid] |
| Related Proposal / Agreement | [Reference] |

**Pilot Objective:**  
[Describe the specific customer problem and the outcome this pilot is intended to validate.]

## 2. Problem Definition

**Current Workflow:**  
[Describe how the customer handles the process today.]

**Problem:**  
[Describe the issue supported by customer evidence.]

**Affected Users / Teams:**  
[Identify relevant roles.]

**Frequency and Impact:**  
[Record current frequency, time, cost, delay, error, or service impact where known.]

**Existing Tools and Workarounds:**  
[Document what the customer currently uses.]

**Evidence and Baseline Source:**  
[Record where baseline information came from and when it was measured.]

## 3. Pilot Scope

### Included

| Item | Description | Acceptance Condition |
|---|---|---|
| [Feature / workflow] | [Description] | [How it will be verified] |
| [Feature / workflow] | [Description] | [How it will be verified] |

### Excluded

- [Explicit exclusion]
- [Explicit exclusion]
- [Explicit exclusion]

**Supported Users:** [Who may use the pilot]

**Supported Workflow / Volume:** [Defined limits]

**Pilot Environment:** [Test / Staging / Restricted Production]

**Out-of-Scope Requests:**  
[How additional requests will be handled and approved.]

## 4. Roles and Responsibilities

| Activity | Our Team | Client |
|---|---|---|
| Requirements confirmation | [Owner] | [Owner] |
| Workflow and process information | [Owner] | [Owner] |
| Integration setup | [Owner] | [Owner] |
| Access authorization | [Owner] | [Owner] |
| Development and configuration | [Owner] | [Owner] |
| Testing | [Owner] | [Owner] |
| User acceptance | [Owner] | [Owner] |
| Pilot monitoring | [Owner] | [Owner] |
| Final evaluation | [Owner] | [Owner] |

**Primary Client Contact:** [Name / role]

**Escalation Contact:** [Name / role / approved channel]

## 5. Requirements

| ID | Requirement | Priority | Source / Owner | Acceptance Criteria |
|---|---|---|---|---|
| R-001 | [Requirement] | [Must / Should / Could] | [Source] | [Criteria] |
| R-002 | [Requirement] | [Must / Should / Could] | [Source] | [Criteria] |

**Functional Requirements:**  
[Inputs, processing rules, outputs, user actions, and exception handling.]

**Non-Functional Requirements:**  
[Availability, performance, reliability, usability, and maintainability expectations.]

## 6. Solution Design

**Proposed Workflow:**  
[Describe the proposed future workflow.]

**Systems and Integrations:**

| System | Purpose | Integration Method | Owner / Approval |
|---|---|---|---|
| [System] | [Purpose] | [API / Webhook / Platform / Other] | [Owner] |

**Data Inputs:** [Approved data required]

**Data Outputs:** [Records, messages, reports, or actions produced]

**AI Components (if applicable):** [Model or service, intended use, validation, and limitations]

**Manual Review Points:** [Steps requiring human review or approval]

**Failure Handling:** [Timeouts, retries, logging, alerting, and fallback behavior]

## 7. Baseline and Success Criteria

Capture the current process before the pilot begins. Agree on the measurement period, data source, and target with the client.

| KPI | Baseline | Target | Measurement Method | Owner |
|---|---|---|---|---|
| Processing Time | [Value] | [Target] | [Method] | [Owner] |
| Manual Effort | [Value] | [Target] | [Method] | [Owner] |
| Error Rate | [Value] | [Target] | [Method] | [Owner] |
| Workflow Completion | [Value] | [Target] | [Method] | [Owner] |
| User Satisfaction | [Value] | [Target] | [Method] | [Owner] |

**Measurement Period:** [Start and end dates]

**Success Decision Rule:**  
[Define what must be true for the pilot to be considered successful.]

Do not promise a percentage improvement unless it is supported by baseline evidence and a realistic implementation assessment.

## 8. Data, Security, and Access

- [ ] Client has approved the systems and data required for the pilot.
- [ ] Access is limited to the minimum required permissions.
- [ ] Credentials are stored using an approved secure method.
- [ ] Credentials are not included in source code, meeting notes, or ordinary project documents.
- [ ] Test data is used where possible.
- [ ] Data retention and deletion expectations are documented.
- [ ] Logging avoids unnecessary sensitive information.
- [ ] Relevant privacy, contractual, and regulatory requirements have been reviewed.

**Approved Data Categories:** [List]

**Prohibited Data:** [List]

**Access Owner:** [Name / role]

**Access Removal Date / Condition:** [Date or condition]

**Additional Security Requirements:** [Details]

## 9. Human Approval and Operational Controls

Identify actions that must not happen without authorized human approval.

| Action | Automatic / Approval Required | Approver | Control |
|---|---|---|---|
| [Action] | [Classification] | [Role] | [Approval method] |

Examples of consequential actions include payments, refunds, order confirmation, financial record changes, inventory adjustments, and sensitive external communications.

**Manual Fallback Process:** [How the client can continue work manually]

**Emergency Stop Method:** [How the automation can be disabled]

**Rollback / Recovery Plan:** [How incorrect changes or failed processing will be handled]

## 10. Timeline and Milestones

| Milestone | Planned Date | Owner | Status | Notes |
|---|---|---|---|---|
| Scope and agreement confirmed | [Date] | [Owner] | [Status] | [Notes] |
| Workflow documented | [Date] | [Owner] | [Status] | [Notes] |
| Solution designed | [Date] | [Owner] | [Status] | [Notes] |
| Internal testing completed | [Date] | [Owner] | [Status] | [Notes] |
| Client approval to start pilot | [Date] | [Owner] | [Status] | [Notes] |
| Pilot review | [Date] | [Owner] | [Status] | [Notes] |
| Final evaluation | [Date] | [Owner] | [Status] | [Notes] |

## 11. Testing and Acceptance

| Test ID | Scenario | Expected Result | Actual Result | Status | Issue Reference |
|---|---|---|---|---|---|
| T-001 | [Scenario] | [Result] | [Result] | [Pass / Fail / Blocked] | [Reference] |
| T-002 | [Scenario] | [Result] | [Result] | [Pass / Fail / Blocked] | [Reference] |

**Critical Defects:** [List]

**Known Limitations:** [List]

**Client Acceptance Conditions:** [List]

**Approval to Run Pilot:** [Name / role / date / evidence of approval]

A successful internal test does not replace client approval for use in the client's environment.

## 12. Communication and Issue Management

**Update Frequency:** [Daily / Weekly / Milestone-based / Other]

**Approved Communication Channel:** [Channel]

**Issue Reporting Method:** [Method]

| Issue ID | Description | Severity | Owner | Status | Resolution |
|---|---|---|---|---|---|
| I-001 | [Description] | [Critical / High / Medium / Low] | [Owner] | [Status] | [Resolution] |

## 13. Commercial Terms

| Item | Agreed Details |
|---|---|
| Pilot Fee | [Amount / Free] |
| Payment Schedule | [Terms] |
| Third-Party Costs | [Responsibility and limits] |
| Hosting / Infrastructure Costs | [Responsibility and limits] |
| Pilot Duration | [Duration] |
| Included Support | [Scope and availability] |
| Change Requests | [Approval and pricing process] |
| Post-Pilot Options | [Paid implementation / Extension / Closure] |

**Commercial Approval:** [Names, roles, and date]

**Agreement Reference:** [Link or document identifier]

## 14. Pilot Results

**Actual Pilot Period:** [Dates]

| KPI | Baseline | Actual Result | Difference | Evidence / Source |
|---|---|---|---|---|
| [KPI] | [Value] | [Value] | [Difference] | [Source] |

**What Worked Well:**  
[Notes]

**What Did Not Work as Expected:**  
[Notes]

**User Feedback:**  
[Notes]

**Technical Issues and Resolutions:**  
[Notes]

**Operating and Third-Party Costs:**  
[Notes]

**Remaining Risks and Limitations:**  
[Notes]

## 15. Final Evaluation and Decision

Select one outcome:

- [ ] Successful — proceed to a paid implementation or agreed next phase.
- [ ] Partially successful — improvements are required before continuation.
- [ ] Inconclusive — additional testing or evidence is required.
- [ ] Unsuccessful — do not proceed in the current form.
- [ ] Cancelled — pilot stopped before completion.

**Decision Rationale:**  
[Evidence-based explanation]

**Client Feedback / Approval:**  
[Summary and reference]

**Agreed Next Steps:**  
[Actions, owners, and dates]

**Customer Data and Access Cleanup:**  
[Confirm deletion, return, retention, and access revocation as agreed.]

**Internal Lessons Learned:**  
[What should change in future pilots?]

## 16. Sign-Off

| Role | Name | Approval / Signature Reference | Date |
|---|---|---|---|
| Client Representative | [Name] | [Approval reference] | [Date] |
| Our Project Owner | [Name] | [Approval reference] | [Date] |

**Related Documents:**
- [Pilot Project Plan](../05-pilot-project-plan.md)
- [Product Development Roadmap](../06-product-development-roadmap.md)
- [Client Handling Playbook](../08-client-handling-playbook.md)
- [Customer Discovery Template](customer-discovery-template.md)
