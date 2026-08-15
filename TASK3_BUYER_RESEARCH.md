# Task 3: real-buyer research for SuperDocs

Research date: 15 August 2026

## How to read this list

These are buyer hypotheses, not claims that a company has asked for SuperDocs or that a named person has a live procurement need. Every company, person and public workflow signal below is evidence-backed. The stated pain point and proposed use case are explicitly my inference from that evidence. Titles marked for verification came from older public material and must be checked immediately before outreach.

I would approach these people through the company’s normal business channels only. No personal contact details are collected or inferred here.

## 1. Riot Games: localized live-service release packs

**Relevant person:** Kat Wong, publicly described as a Program Manager on Riot’s Localization team in February 2023. Verify current title before outreach.

**Public evidence:** Riot says its localization team translates and tests game, publishing, esports and entertainment content in more than 20 languages, with cultural resonance as part of the remit. [Riot profile](https://www.riotgames.com/en/news/kat-riot-lgbtq-localization)

**Likely pain point, inferred:** A seasonal game update can carry UI strings, event rules, esports copy and social or publishing content. A plain spreadsheet does not make differences, protected player names, markup and last-mile approval obvious to everyone involved.

**Specific SuperDocs use case:** Embed SuperDocs in a localization-release workspace that produces one review document per language for a VALORANT or League patch. The reviewer sees source and target text together, token and markup changes are surfaced, and publishing only receives an approved DOCX handoff.

**Why SuperDocs fits:** This is a controlled rich-document review surface inside Riot’s existing localization workflow, not a replacement translation engine. It gives program managers a reviewable approval artifact for high-visibility releases.

## 2. Roblox: creator-facing international release content

**Relevant person:** Zhen Fang, publicly named as Head of International in Roblox material from 2023. Verify current title before outreach.

**Public evidence:** Roblox says its Creator team faced the task of translating platform and in-experience content across 15 supported languages, and names Zhen Fang in the discussion of international localization. [Roblox localization engineering post](https://about.roblox.com/newsroom/2023/10/inside-the-tech-solving-for-automatic-translations-on-roblox)

**Likely pain point, inferred:** Automatic translation can provide reach, but creator guidance, safety copy and launch announcements need a human-readable review record where gameplay terms, URLs and product identifiers are not silently changed.

**Specific SuperDocs use case:** Generate a localized creator-release packet for a new platform feature. International reviewers approve language-specific guidance, policy copy and examples while protected links, Roblox terms and code snippets stay intact.

**Why SuperDocs fits:** The product can sit between automated drafting and final publishing, providing a human-approved document rather than asking Roblox to move all international content into another system.

## 3. Duolingo: UI-string readiness reviews

**Relevant person:** Luis von Ahn, Co-Founder and CEO.

**Public evidence:** Duolingo describes a localization team that creates and optimizes user-facing UI strings, and its investor materials identify Luis von Ahn as Co-Founder and CEO. [Duolingo localization post](https://blog.duolingo.com/how-duolingo-keeps-its-spanish-localization-inclusive-2/) and [company release](https://investors.duolingo.com/static-files/762ee063-4fda-4eb8-9331-3b940f00889e)

**Likely pain point, inferred:** Small UI strings can carry variables, interpolation tokens and tight screen limits. Linguistic quality alone does not catch a broken placeholder or a translation that no longer fits a mobile screen.

**Specific SuperDocs use case:** Run new lesson and streak-flow strings through a locale review pack. Translators review the localized text, while a preflight report flags changed placeholders, markup and potentially wide target strings before the strings ship.

**Why SuperDocs fits:** This is a narrow quality gate on top of Duolingo’s translation process. The document view lets a reviewer approve the exact table exported to the build pipeline.

## 4. CoachHub: multilingual coaching-resource QA

**Relevant person:** Georgiana Lazar, publicly identified as Localization Manager at CoachHub. Verify current title before outreach.

**Public evidence:** CoachHub’s RWS case study says it localized its platform into eight languages, used internal linguists and QA tooling, and entered 11 new markets in 18 months. [CoachHub case study](https://www.rws.com/localization/services/resources/coachhub-case-study/)

**Likely pain point, inferred:** Resource-library pages, coaching guides and app copy must stay consistent across markets while various language reviewers need a shared, auditable sign-off point.

**Specific SuperDocs use case:** Create a per-market review pack for a new coaching programme: source guidance, localized resource text, terminology notes and reviewer decisions remain in one controlled document, which can be exported to the language vendor after approval.

**Why SuperDocs fits:** It complements CoachHub’s TMS by handling the human review artifact that crosses product, content and stakeholder teams.

## 5. Khan Academy: curriculum-aligned localization approvals

**Relevant person:** Sal Khan, Founder and CEO.

**Public evidence:** Khan Academy’s current leadership page identifies Sal Khan as Founder and CEO. Its support documentation says Language Advocates review translations, coordinate localizations and map material to original English content and local curricula. [Leadership page](https://www.khanacademy.org/about/our-board) and [Advocate workflow](https://support.khanacademy.org/hc/en-us/articles/226319087-New-Language-Advocates-an-overview-of-the-role-of-advocate)

**Likely pain point, inferred:** A curriculum adaptation needs more than word-for-word translation. Local advocates must show what changed, why it matches a national curriculum and who approved it.

**Specific SuperDocs use case:** Produce a curriculum-alignment review pack for one translated maths unit. Each localization decision links the original exercise, local adaptation and reviewer approval, then exports a record for educators and regional partners.

**Why SuperDocs fits:** It adds a portable, reviewable approval layer without replacing Khan Academy’s translation portal or volunteer tooling.

## 6. Deel: country-specific employment agreement packs

**Relevant person:** Alex Bouaziz, Co-Founder and CEO.

**Public evidence:** Deel identifies Alex Bouaziz as its Co-Founder and CEO and positions the company around global HR and workforce management. [Deel leadership profile](https://www.deel.com/leadership-team/alex-bouaziz/)

**Likely pain point, inferred:** Employment agreements, local addenda and onboarding letters reuse legal clauses, names, compensation fields and country-specific language. A minor field or clause error is costly and requires clear legal approval.

**Specific SuperDocs use case:** In a country onboarding flow, render the employment agreement and required addenda inside the customer workspace. Legal operations reviews only the highlighted country clauses and variable values, approves the final packet and receives a DOCX/PDF-ready record.

**Why SuperDocs fits:** The API can provide a document editor and tracked approval surface inside Deel rather than directing users to download, edit and re-upload legal paperwork.

## 7. Flexport: shipment-exception documentation packets

**Relevant person:** Ryan Petersen, Founder and CEO.

**Public evidence:** Flexport identifies Ryan Petersen as Founder and CEO. Its company materials describe international trade as requiring people in different locations, roles and industries to collaborate, and its logistics discussion references bills of lading and shipment manifests. [CEO statement](https://www.flexport.com/careers/diversity-inclusion/ceo-statement/) and [shipping-document discussion](https://www.flexport.com/blog/ryan-petersen-y-combinator-interview/)

**Likely pain point, inferred:** When a shipment has a customs, invoice or routing exception, operations needs one reliable customer-facing packet instead of fragmented notes and attachments. Reference numbers and trade terms cannot be casually altered.

**Specific SuperDocs use case:** Add a "review exception packet" action to a shipment page. It assembles the bill-of-lading reference, manifest details, customer explanation and proposed next steps; an operations reviewer approves the document before it is sent or stored.

**Why SuperDocs fits:** SuperDocs supplies the editable, auditable document experience while Flexport remains the system of record for shipment data.

## 8. Procore: subcontractor change-order justifications

**Relevant person:** Wyatt Jenkins, Chief Product Officer.

**Public evidence:** Procore’s current materials identify Wyatt Jenkins as Chief Product Officer and describe a connected construction platform where customers can manage bids, store drawings and track work from preconstruction to closeout. [Procore leadership profile](https://www.procore.com/blog/getting-to-know-wyatt-jenkins) and [Procore platform discussion](https://www.procore.com/webinars/embrace-the-future-of-construction)

**Likely pain point, inferred:** Change-order justifications combine scope text, drawing references, contractor inputs, budget codes and approvals. They frequently move across organizations, so an untracked or mismatched attachment can stall payment and decisions.

**Specific SuperDocs use case:** Create a reviewable change-order narrative from Procore project data. The general contractor edits the explanation in-context, reviewers see cited drawing or RFI references, and the approved document becomes the subcontractor handoff.

**Why SuperDocs fits:** This is an embedded project-document workflow, not a replacement for Procore’s drawing or financial systems.

## 9. OneTrust: vendor-risk response and DPA exhibits

**Relevant person:** Digvijay (DV) Lamba, Chief Product & Technology Officer.

**Public evidence:** OneTrust identifies DV Lamba as Chief Product & Technology Officer. Its vendor-risk workflow covers third-party assessments, evidence collection, contract and Data Processing Agreement lifecycle work, including key contractual clauses. [OneTrust leadership](https://aem-int.onetrust.com/content/onetrust/us/en/about-us) and [vendor-risk workflow](https://www.onetrust.com/news/onetrust-vendor-risk-management-privacytech/)

**Likely pain point, inferred:** A risk score alone is not enough when a security reviewer needs to inspect a vendor response, evidence and negotiated DPA language as one decision package.

**Specific SuperDocs use case:** Let a OneTrust customer open a generated vendor-risk response pack in-app. It includes questionnaire answers, referenced evidence and the relevant DPA exhibit; risk and legal reviewers can make controlled edits and approve a version for the vendor file.

**Why SuperDocs fits:** It fills the editable, human-review document layer around data that OneTrust already governs, without replacing OneTrust’s risk model or system of record.

## 10. Vanta: policy-exception and audit-evidence packages

**Relevant person:** Christina Cacioppo, CEO and Founder.

**Public evidence:** Vanta identifies Christina Cacioppo as CEO and Founder. It describes a trust graph of controls, vendor relationships, evidence and compliance obligations, while its ISO 27001 account describes policy updates, risk assessment, internal audit and formal management review. [Vanta leadership](https://www.vanta.com/company/about), [Trust Graph announcement](https://www.vanta.com/resources/vanta-crosses-300m-in-arr-as-growth-accelerates), and [ISO 27001 account](https://www.vanta.com/resources/vanta-is-iso-27001-certified)

**Likely pain point, inferred:** Compliance teams collect structured evidence in a platform but still need a clear, editable and approvable packet for a policy exception or management review. The narrative must stay linked to the underlying control evidence.

**Specific SuperDocs use case:** From a control page, generate a policy-exception review packet that pre-populates the affected control, owner, evidence links, risk acceptance text and expiry date. Security leadership edits and approves the exact document retained for the audit trail.

**Why SuperDocs fits:** SuperDocs provides a governed document experience for the narrative and approval work that surrounds Vanta’s structured control data.

## Prioritization

Start with Riot, Roblox, Duolingo, CoachHub and Procore. Their public material demonstrates a clear high-volume localization or multi-party document workflow that maps directly to a short, measurable pilot. Deel, Flexport, OneTrust and Vanta are strong embedded-document API prospects but require discovery to confirm whether they already have a satisfactory native editor. Khan Academy is mission-aligned and concrete, but should be approached as a partnership or discounted nonprofit pilot rather than a near-term enterprise sale.

## Outreach standard

An initial message should state the observed public workflow, propose the narrow pilot above, ask one discovery question and offer a short demo. It should not say that the company has a known problem, imply access to private workflows, or promise a replacement of its existing localization, TMS, compliance or system-of-record tooling.
