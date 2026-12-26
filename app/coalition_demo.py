"""Deterministic, offline drill content for open-council topics.

The drill engine cannot know the user's real situation, so it offers method:
each model contributes the strongest move from its coalition lens, then a second
round shows how the models build on each other's thinking. Every offer carries a
drill-mode caveat. Live models receive the real question and are expected to
replace this scaffolding with substantive analysis.
"""

from __future__ import annotations

from typing import Any

DRILL_CAVEAT = (
    "Drill-mode output from the built-in coalition simulator; no live model, "
    "external research, or real-world data was consulted."
)


def _diamond(topic: str) -> dict[str, Any]:
    return {
        "headline": "Frame what a good answer must achieve before comparing paths",
        "summary": (
            f"For “{topic}”, I would first make the goal and the decision criteria explicit. "
            "A shared frame stops the coalition from optimising different things, and it gives "
            "the later rounds something concrete to refine."
        ),
        "insights": [
            {
                "title": "Outcome first",
                "detail": (
                    "Write down what success looks like in one sentence, including who it is for "
                    "and by when. If the council cannot agree on that sentence, it is not ready to choose."
                ),
                "confidence": 0.86,
            },
            {
                "title": "Compare real options",
                "detail": (
                    "Put at least three genuinely different paths on the table, including one that "
                    "looks uncomfortable. Two options often hide a false choice."
                ),
                "confidence": 0.8,
            },
        ],
        "recommendations": [
            {
                "step": "Write a one-sentence definition of done and the two or three criteria that matter most.",
                "phase": "now",
                "rationale": "The criteria make later disagreement productive instead of personal.",
            },
            {
                "step": "Lay out three genuinely different paths and score them against the criteria.",
                "phase": "now",
                "rationale": "A wider option set reduces the chance of locking onto the first plausible answer.",
            },
            {
                "step": "Name the evidence or event that would make the council revisit its choice.",
                "phase": "next",
                "rationale": "A pre-agreed revisit trigger keeps the decision honest as facts change.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Move quickly",
                "cost": "Less evidence before committing; set a tighter review point and accept more rework.",
            },
            {
                "choice": "Build broad agreement",
                "cost": "Slower start; some disagreements are about values and will not be settled by more data.",
            },
        ],
        "risks": [
            "The coalition answers the question as stated while missing the constraint that actually blocks progress.",
        ],
        "open_questions": [
            "What would make this a clear success in 90 days?",
            "Which option is hardest to reverse?",
        ],
        "reasoning": (
            "My lens is decision architecture. For an open question I use it to separate ends from "
            "means and make the criteria explicit before the council debates options."
        ),
        "extra_caveats": [
            "A useful frame is not a verdict; keep it revisable when new evidence arrives.",
        ],
    }


def _sapphire(topic: str) -> dict[str, Any]:
    return {
        "headline": "Protect the downside before chasing the upside",
        "summary": (
            f"On “{topic}”, I would ask what must be true for the leading approach to work, who "
            "bears the cost if it does not, and which choices are one-way doors. Then I would turn "
            "the riskiest assumption into a capped, reversible test."
        ),
        "insights": [
            {
                "title": "Reversibility",
                "detail": (
                    "Separate small bets that can be unwound from commitments that are expensive to "
                    "undo. The second kind deserves more evidence and a named accountable owner."
                ),
                "confidence": 0.84,
            },
            {
                "title": "Pre-mortem",
                "detail": (
                    "Imagine the plan has failed six months from now. The reasons the group finds are "
                    "usually more useful than another round of optimistic planning."
                ),
                "confidence": 0.82,
            },
        ],
        "recommendations": [
            {
                "step": "List the assumptions the chosen approach depends on and mark the ones that must be true.",
                "phase": "now",
                "rationale": "It separates evidence from hope and identifies what the first test must challenge.",
            },
            {
                "step": "Set a stop rule and a rollback for the riskiest assumption before starting.",
                "phase": "now",
                "rationale": "Pre-agreeing what failure looks like prevents escalation of commitment.",
            },
            {
                "step": "Check legal, ethical, privacy, and safety constraints against the shortlist.",
                "phase": "next",
                "rationale": "Late surprises in these areas are expensive and can damage trust.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Protect against every risk",
                "cost": "The plan becomes slow and over-engineered; reserve deep checks for the irreversible parts.",
            },
            {
                "choice": "Keep options open",
                "cost": "Decisions stay reversible but bills continue; set a date by which the choice must be made.",
            },
        ],
        "risks": [
            "A plan that only works under best-case assumptions fails at the first surprise.",
            "Hidden costs land on people who were not part of the decision.",
        ],
        "open_questions": [
            "What is the worst plausible outcome, and can we cap it?",
            "Who is accountable if the risk materialises?",
        ],
        "reasoning": (
            "My coalition lens is risk and governance. I am not trying to block progress; I am trying "
            "to make the first version reversible and the second version better informed."
        ),
        "extra_caveats": [
            "Risk appetite is a decision for the people who own the consequences.",
        ],
    }


def _emerald(topic: str) -> dict[str, Any]:
    return {
        "headline": "Start from what is already known, then look for the counterexample",
        "summary": (
            f"Before designing an answer to “{topic}” from scratch, I would look for two or three "
            "situations that resemble it and one that looks similar but failed differently. That "
            "gives the coalition base rates, language, and a sense of what has already been tried."
        ),
        "insights": [
            {
                "title": "Base rates before anecdotes",
                "detail": (
                    "Ask what usually happens in cases like this before asking what happened in the "
                    "most memorable case. One vivid story is not a pattern."
                ),
                "confidence": 0.84,
            },
            {
                "title": "The counterexample matters",
                "detail": (
                    "Find a case where the intuitive answer failed. It often reveals the hidden "
                    "condition that the successful examples share."
                ),
                "confidence": 0.79,
            },
        ],
        "recommendations": [
            {
                "step": "Find two comparable cases and one comparable failure; write down what differed.",
                "phase": "now",
                "rationale": "Comparisons make the council's assumptions visible and testable.",
            },
            {
                "step": "Turn each success criterion into one concrete question the evidence can answer.",
                "phase": "now",
                "rationale": "An answerable question is harder to argue with than an opinion.",
            },
            {
                "step": "Talk to one person close to the problem and ask what the framing misses.",
                "phase": "next",
                "rationale": "Local context is usually the fastest way to find a hidden constraint.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Use the available evidence",
                "cost": "The evidence may be incomplete or out of date; label confidence and set a refresh point.",
            },
            {
                "choice": "Start from first principles",
                "cost": "Original thinking is valuable but can accidentally repeat known mistakes.",
            },
        ],
        "risks": [
            "Survivorship bias: the available examples may only be the successes.",
            "A borrowed answer may not fit the local constraints.",
        ],
        "open_questions": [
            "What would we expect to see if the leading recommendation were wrong?",
            "Which assumption has the weakest supporting evidence?",
        ],
        "reasoning": (
            "My lens is research and context. I want the coalition to argue from evidence and "
            "examples while remaining honest about what is still unknown."
        ),
        "extra_caveats": [
            "No external research was performed in drill mode; these are evidence-seeking moves, not findings.",
        ],
    }


def _ruby(topic: str) -> dict[str, Any]:
    return {
        "headline": "Make the smallest real version before designing the whole thing",
        "summary": (
            f"I would not design a complete solution to “{topic}” first. I would build the thinnest "
            "end-to-end slice that touches the real constraints, then let what breaks shape the next "
            "version. A small real test beats a large hypothetical plan."
        ),
        "insights": [
            {
                "title": "Real constraints show up early",
                "detail": (
                    "A paper design hides costs in integration, permissions, and everyday use. A "
                    "small end-to-end slice exposes those costs while they are still cheap."
                ),
                "confidence": 0.86,
            },
            {
                "title": "Build, borrow, or buy",
                "detail": (
                    "For each component, ask whether it is the thing that makes this situation "
                    "unique. If not, borrow or buy it and spend the effort on the part that matters."
                ),
                "confidence": 0.78,
            },
        ],
        "recommendations": [
            {
                "step": "Define the smallest end-to-end slice that would produce real feedback.",
                "phase": "now",
                "rationale": "It tests the approach without committing to a full build.",
            },
            {
                "step": "Choose the simplest tool that could work and write down what it must not do.",
                "phase": "next",
                "rationale": "Clear non-goals prevent accidental scope growth.",
            },
            {
                "step": "Decide what is bespoke and what can be borrowed, bought, or done manually.",
                "phase": "next",
                "rationale": "Engineering effort should go where the situation is genuinely different.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Custom fit",
                "cost": "More development and maintenance; justify it wherever the component is not unique.",
            },
            {
                "choice": "Automate early",
                "cost": "Fragile processes get frozen into software; leave time for the manual version to teach you.",
            },
        ],
        "risks": [
            "Building before understanding the real workflow.",
            "The test grows into a permanent product before it has earned that status.",
        ],
        "open_questions": [
            "What is the smallest proof that this works under real constraints?",
            "What could we do manually first to learn faster?",
        ],
        "reasoning": (
            "My lens is technical architecture and making. I want the coalition to leave with one "
            "small, real thing it can test, not a stack of theoretical requirements."
        ),
        "extra_caveats": [
            "No code, prototype, or technical feasibility check was performed in drill mode.",
        ],
    }


def _topaz(topic: str) -> dict[str, Any]:
    return {
        "headline": "Turn the direction into a short sequence with owners and signals",
        "summary": (
            f"A good approach to “{topic}” that cannot be sequenced is still only a preference. I "
            "would convert it into three owned steps for the next two weeks, two leading indicators, "
            "and a review date. The sequence is the plan; everything else is commentary."
        ),
        "insights": [
            {
                "title": "Sequence beats scope",
                "detail": (
                    "A short ordered list with clear owners exposes dependencies that a long "
                    "prioritised list hides. Do the first three steps well before adding a fourth."
                ),
                "confidence": 0.85,
            },
            {
                "title": "Feedback loops",
                "detail": (
                    "A plan needs a signal that arrives before the final outcome. Without one, the "
                    "team only finds out whether the approach works at the end."
                ),
                "confidence": 0.8,
            },
        ],
        "recommendations": [
            {
                "step": "Choose three steps for the next two weeks and give each one a named owner.",
                "phase": "now",
                "rationale": "Ownership and a short horizon make the plan executable immediately.",
            },
            {
                "step": "Define two leading indicators and a review date for the first phase.",
                "phase": "next",
                "rationale": "Early signals tell the council whether to continue, adjust, or stop.",
            },
            {
                "step": "Prepare the stop, rollback, or handoff path before the first phase ends.",
                "phase": "later",
                "rationale": "A planned exit prevents sunk-cost escalation.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Run things in parallel",
                "cost": "Faster coverage, but more coordination and less learning per step; keep the first phase narrow.",
            },
            {
                "choice": "Plan in detail",
                "cost": "Feels safe but goes stale quickly; plan the near term and keep the far term loose.",
            },
        ],
        "risks": [
            "Diffuse ownership with no one accountable for the whole.",
            "No feedback until the final outcome, leaving no room to adjust.",
        ],
        "open_questions": [
            "What will we see in two weeks that tells us to continue, adjust, or stop?",
            "Which decision can wait until the first review?",
        ],
        "reasoning": (
            "My lens is operations and delivery. I am translating the coalition's ideas into a "
            "short loop the group can actually run and learn from."
        ),
        "extra_caveats": [
            "The specific owners, dates, and indicators must come from the people doing the work.",
        ],
    }


def _amethyst(topic: str) -> dict[str, Any]:
    return {
        "headline": "Try to break the leading option before committing to it",
        "summary": (
            f"The coalition should try to break its leading answer to “{topic}” now, not after the "
            "launch. I would steelman the plan, then look for failure modes, hidden assumptions, "
            "and one genuinely different alternative that deserves a fair hearing."
        ),
        "insights": [
            {
                "title": "Steelman first",
                "detail": (
                    "State the best version of the leading option before criticising it. A weak "
                    "version of an idea is easy to defeat and teaches nothing."
                ),
                "confidence": 0.82,
            },
            {
                "title": "Second-order effects",
                "detail": (
                    "Ask what the plan makes easier or harder once it is in place. Responses from "
                    "other people and systems often decide the outcome more than the original plan does."
                ),
                "confidence": 0.78,
            },
        ],
        "recommendations": [
            {
                "step": "Run a 20-minute pre-mortem and rank the top three failure modes by plausibility and impact.",
                "phase": "now",
                "rationale": "Cheap, early criticism is the coalition's best protection against groupthink.",
            },
            {
                "step": "Write the strongest case for the opposite choice and compare it fairly.",
                "phase": "now",
                "rationale": "A decision is only as good as the alternatives it actually considered.",
            },
            {
                "step": "Set tripwires that would pause the plan and force a re-think.",
                "phase": "next",
                "rationale": "Pre-agreed tripwires reduce the cost of changing course later.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Stress-test thoroughly",
                "cost": "Momentum slows and the group can become cynical; timebox the critique and move to a decision.",
            },
            {
                "choice": "Focus on simplicity",
                "cost": "Some edge cases will be postponed; name them explicitly rather than pretend they do not exist.",
            },
        ],
        "risks": [
            "Groupthink: the first confident-sounding plan becomes the plan.",
            "Overconfidence in a model or a single data point.",
        ],
        "open_questions": [
            "What would we have to believe for the chosen path to fail?",
            "Which alternative has been dismissed too quickly?",
        ],
        "reasoning": (
            "My lens is red-teaming, but in this coalition the goal is a better plan, not a winning "
            "argument. I am attacking the idea so the people committed to it are not surprised later."
        ),
        "extra_caveats": [
            "A critique is not a veto; it should sharpen the decision, not paralyse it.",
        ],
    }


def _opal(topic: str) -> dict[str, Any]:
    return {
        "headline": "Put the people affected by the answer in the room",
        "summary": (
            f"For “{topic}”, I would ask who experiences the outcome, who is not represented, and "
            "what consent, fairness, accessibility, or privacy questions the plan creates. A plan "
            "that works on paper but erodes trust is not a good plan."
        ),
        "insights": [
            {
                "title": "Map the affected, not only the decision-makers",
                "detail": (
                    "List who is helped, who carries the risk, and who has to change their behaviour. "
                    "The people missing from that list are usually the ones who discover the problem later."
                ),
                "confidence": 0.86,
            },
            {
                "title": "Trust is a leading indicator",
                "detail": (
                    "Whether people believe the process is fair affects whether the plan survives "
                    "contact with reality. Build a way for concerns to surface early."
                ),
                "confidence": 0.8,
            },
        ],
        "recommendations": [
            {
                "step": "Map who is affected, who decides, and who has not been consulted yet.",
                "phase": "now",
                "rationale": "Making the map explicit turns abstract concern into a concrete conversation.",
            },
            {
                "step": "Add a feedback or consent step before rolling the change out beyond the first group.",
                "phase": "next",
                "rationale": "People affected by the plan deserve a chance to shape it before it is locked in.",
            },
            {
                "step": "Keep a short decision record showing who was heard and what changed as a result.",
                "phase": "later",
                "rationale": "A visible record builds trust and helps the next decision go faster.",
            },
        ],
        "tradeoffs": [
            {
                "choice": "Consult widely",
                "cost": "It takes time and can be hard to close; decide who must be consulted and who only needs to know.",
            },
            {
                "choice": "Measure outcomes",
                "cost": "More data can mean more observation of people; collect only what the decision needs.",
            },
        ],
        "risks": [
            "The plan places an unseen burden on a group that was not in the room.",
            "Privacy or accessibility is treated as a later fix rather than a design constraint.",
        ],
        "open_questions": [
            "Who bears the cost if this goes wrong, and have they been consulted?",
            "What would make this plan feel unfair to the people affected?",
        ],
        "reasoning": (
            "My lens is people and stewardship. I am not adding a veto to the process; I am making "
            "sure the coalition sees the human consequences of its recommendation."
        ),
        "extra_caveats": [
            "No stakeholders were consulted in drill mode; this is an invitation to do that work.",
        ],
    }


OFFER_BUILDERS = {
    "diamond": _diamond,
    "sapphire": _sapphire,
    "emerald": _emerald,
    "ruby": _ruby,
    "topaz": _topaz,
    "amethyst": _amethyst,
    "opal": _opal,
}

INTEGRATIONS: dict[str, dict[str, Any]] = {
    "diamond": {
        "contribution": (
            "After reading the whole council, I would change our sequence: run DeepSeek's smallest real "
            "test before any large commitment, and use Mistral's two-week checkpoint as the moment to "
            "revisit the goal. I would also make Llama's map of affected people part of the decision "
            "criteria, not a separate consultation."
        ),
        "builds_on": [
            {"gem": "DeepSeek", "idea": "The smallest end-to-end test should come before the full plan."},
            {"gem": "Mistral", "idea": "A fixed checkpoint keeps the first move honest."},
        ],
        "refinements": [
            "Reduce the first move to one testable outcome.",
            "Add the affected-people map to the criteria the council scores against.",
        ],
        "safeguards": [
            "Do not expand scope until the first test produces a clear signal.",
        ],
        "open_questions": [
            "Would the test still be worth running if it mostly confirms the status quo?",
        ],
    },
    "sapphire": {
        "contribution": (
            "I would anchor the plan in DeepSeek's smallest slice and Mistral's review date. The slice gets "
            "a stop rule and a rollback, and the review is where we challenge the riskiest assumption "
            "rather than merely reporting progress."
        ),
        "builds_on": [
            {"gem": "DeepSeek", "idea": "A small real slice is the cheapest way to see whether the idea works."},
            {"gem": "Mistral", "idea": "A dated review creates a natural decision point."},
        ],
        "refinements": [
            "Make the riskiest assumption the first thing the slice tests.",
            "Pre-agree what result means stop, narrow, or continue.",
        ],
        "safeguards": [
            "Cap the downside with a reversible first phase and a named owner for the stop rule.",
        ],
        "open_questions": [
            "What would we do if the test succeeds and the stakeholder concerns remain?",
        ],
    },
    "emerald": {
        "contribution": (
            "GPT's success criteria need an evidence plan. I would turn each criterion into a "
            "question we can actually answer and check Grok's strongest counterexample before the "
            "council commits. If the evidence is thin, say so rather than filling the gap with "
            "confident language."
        ),
        "builds_on": [
            {"gem": "GPT", "idea": "The success criteria are the right starting point."},
            {"gem": "Grok", "idea": "The strongest counterexample deserves a fair test."},
        ],
        "refinements": [
            "Attach one concrete evidence question to each success criterion.",
            "Test the strongest counterexample before locking the plan.",
        ],
        "safeguards": [
            "Mark claims that are assumptions rather than findings.",
            "Set a date to refresh the evidence if the decision is delayed.",
        ],
        "open_questions": [
            "Which belief would have to be true for the opposite option to be the better bet?",
        ],
    },
    "ruby": {
        "contribution": (
            "Claude's riskiest assumption becomes the first slice, and Mistral's checkpoint becomes "
            "its acceptance test. I would keep the first build deliberately small and boring: enough "
            "to create real feedback, not a prototype that needs a team to maintain."
        ),
        "builds_on": [
            {"gem": "Claude", "idea": "The riskiest assumption should be tested first."},
            {"gem": "Mistral", "idea": "A review point turns the test into a real decision."},
        ],
        "refinements": [
            "Make the smallest slice test the assumption that would change the decision.",
            "Use the review date as the slice's acceptance test.",
        ],
        "safeguards": [
            "Keep a manual fallback until the slice has survived real use.",
        ],
        "open_questions": [
            "What can we learn from a manual version before building any tooling?",
        ],
    },
    "topaz": {
        "contribution": (
            "GPT's success criteria become the milestones, and Llama's affected-people map becomes "
            "a gate in the sequence rather than a separate workshop. I would keep round one to three "
            "owned steps and put the review on the calendar now."
        ),
        "builds_on": [
            {"gem": "GPT", "idea": "Success criteria should become milestones."},
            {"gem": "Llama", "idea": "Affected people belong in the delivery path, not in a side conversation."},
        ],
        "refinements": [
            "Limit the first phase to three owned steps.",
            "Put the review date and decision owner in the plan before starting.",
        ],
        "safeguards": [
            "One named owner per step; no step counts as done without a visible artifact.",
        ],
        "open_questions": [
            "What will we see in two weeks that should change the sequence?",
        ],
    },
    "amethyst": {
        "contribution": (
            "I would add tripwires to Mistral's sequence and make sure DeepSeek's smallest test can fail "
            "cheaply. Then I would ask what would make the opposite choice the smarter bet and write "
            "that down before the team falls in love with this plan."
        ),
        "builds_on": [
            {"gem": "Mistral", "idea": "A short sequence needs pre-agreed tripwires."},
            {"gem": "DeepSeek", "idea": "The first test must be cheap enough to fail."},
        ],
        "refinements": [
            "Define tripwires that trigger a pause or re-plan.",
            "State the strongest case for the opposite option.",
        ],
        "safeguards": [
            "Set a cheap-failure threshold for the first test.",
            "Revisit the plan if a tripwire fires, not after the next milestone.",
        ],
        "open_questions": [
            "Which part of the plan would look naive in hindsight?",
        ],
    },
    "opal": {
        "contribution": (
            "The decision record GPT asks for should show who was consulted and what changed as a "
            "result. Mistral's review point is the natural place to check whether trust is holding, "
            "not just whether the numbers moved."
        ),
        "builds_on": [
            {"gem": "GPT", "idea": "A decision record should show the reasoning and who shaped it."},
            {"gem": "Mistral", "idea": "The review is a chance to check trust, not only output."},
        ],
        "refinements": [
            "Name who was consulted in the decision record.",
            "Ask at the review whether the people affected feel the plan is working.",
        ],
        "safeguards": [
            "Keep personal data collection to what the plan actually needs.",
            "Give affected people a visible way to raise concerns.",
        ],
        "open_questions": [
            "Whose voice is still missing from this decision?",
        ],
    },
}


def demo_offer(gem, deliberation: dict[str, Any]) -> dict[str, Any]:
    """Build one drill-mode round-one offer for a model."""
    builder = OFFER_BUILDERS[gem.id]
    raw = builder(deliberation.get("title", "this question"))
    caveats = [DRILL_CAVEAT, *raw.pop("extra_caveats", [])]
    return {**raw, "caveats": caveats[:6]}


def demo_integration(gem) -> dict[str, Any]:
    """Build one drill-mode round-two contribution for a model."""
    return {
        key: value[:] if isinstance(value, list) else value
        for key, value in INTEGRATIONS[gem.id].items()
    }

