"""Controlled vocabularies for open-council topics."""

from __future__ import annotations

DOMAINS: dict[str, dict[str, str]] = {
    "strategy": {
        "label": "Strategy & direction",
        "hint": "Choices, positioning, priorities, and long-term bets.",
    },
    "product": {
        "label": "Product & design",
        "hint": "Users, features, experience, and product bets.",
    },
    "engineering": {
        "label": "Engineering & technology",
        "hint": "Architecture, build-versus-buy, tooling, and delivery.",
    },
    "business": {
        "label": "Business & operations",
        "hint": "Processes, teams, customers, and ways of working.",
    },
    "research": {
        "label": "Research & learning",
        "hint": "Understanding a topic, evaluating evidence, and learning.",
    },
    "creative": {
        "label": "Creative work",
        "hint": "Writing, design, art, and making things for an audience.",
    },
    "career": {
        "label": "Career & work",
        "hint": "Roles, skills, job searches, and professional growth.",
    },
    "life": {
        "label": "Life & relationships",
        "hint": "Personal decisions, habits, family, and wellbeing.",
    },
    "society": {
        "label": "Society & ethics",
        "hint": "Public questions, communities, fairness, and governance.",
    },
    "other": {
        "label": "Something else",
        "hint": "Anything worth thinking through with seven lenses.",
    },
}

INTENTS: dict[str, dict[str, str]] = {
    "decide": {
        "label": "Decide between options",
        "hint": "Choose a direction and make the trade-offs explicit.",
        "charge": "Help choose a direction and explain what is being traded.",
    },
    "plan": {
        "label": "Plan how to do it",
        "hint": "Turn an intention into a sequenced, practical approach.",
        "charge": "Turn the goal into a sequenced, practical approach.",
    },
    "evaluate": {
        "label": "Evaluate an idea",
        "hint": "Stress-test an idea and say what would make it stronger.",
        "charge": "Stress-test the idea and say what would make it stronger.",
    },
    "solve": {
        "label": "Solve a problem",
        "hint": "Find the real constraint and a workable path forward.",
        "charge": "Find the real constraint and a workable path forward.",
    },
    "explore": {
        "label": "Explore possibilities",
        "hint": "Open up the option space and surface non-obvious angles.",
        "charge": "Open up the option space and surface non-obvious angles.",
    },
    "learn": {
        "label": "Understand or learn",
        "hint": "Build a clear explanation and a learning path.",
        "charge": "Build a clear explanation and a practical learning path.",
    },
}

PHASES: dict[str, str] = {
    "now": "Now",
    "next": "Next",
    "later": "Later",
    "consider": "Consider",
}

PHASE_ORDER: dict[str, int] = {"now": 0, "next": 1, "later": 2, "consider": 3}

