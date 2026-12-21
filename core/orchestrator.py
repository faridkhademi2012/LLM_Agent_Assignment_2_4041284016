from __future__ import annotations

from typing import Any

from core.checks import (
    automatic_problems, count_words, adult_present,
    missing_character_names, story_character_names,
)
from core.parsing import (
    message_text, split_title, editor_approved, editor_score,
    fidelity_ok, checklist_ok, inconsistent_revise_but_clean,
)
from core.request import format_request, length_range
from core.retry import run_agent_with_retry


async def run_workflow(data: dict[str, Any], author, editor, storyteller,
                       max_revisions: int = 2):
    request = format_request(data)
    length = length_range(data["story_request"])
    length_text = (
        f"target about {length[0]} words, ALLOWED RANGE {length[1]}-{length[2]} words"
        if length else "not specified"
    )
    trace: list[str] = []
    removed = data.get("_removed_fields") or []
    if removed:
        trace.append("=== PRIVACY: removed private input fields before calling the model ===\n"
                     + ", ".join(removed))

    raw = message_text(await run_agent_with_retry(
        author, task=f"Write a story using this request:\n{request}\n\nLENGTH: {length_text}"
    ))
    title, draft = split_title(raw)
    trace.append("=== AUTHOR: INITIAL DRAFT ===\n" + raw)

    approved = False
    feedback_history: list[str] = []
    candidates: list[dict[str, Any]] = []
    age = data["child"].get("age")

    for review_number in range(max_revisions + 1):
        actual_count = count_words(draft)
        problems = automatic_problems(draft, length)
        if age is not None and age <= 8 and not adult_present(draft, age):
            problems.append("A responsible adult must accompany the child (age <= 8).")
        checks_text = "\n".join(f"- {p}" for p in problems) if problems else "- all automatic checks passed"

        previous_block = ""
        if feedback_history:
            previous_block = (
                "PREVIOUS ISSUES TO RE-CHECK (for each, output `- <short issue>: RESOLVED` or "
                "`NOT_RESOLVED` with a quote from the current draft):\n"
                + "\n".join(feedback_history)
            )

        review_task = (
            f"USER REQUEST:\n{request}\n\n"
            f"COUNTED STORY WORDS: {actual_count}\n"
            f"LENGTH: {length_text}\n"
            f"AUTOMATIC CHECKS (computed by the program; any failure means REVISE):\n{checks_text}\n\n"
            f"STORY DRAFT:\n{draft}\n\n"
            f"{previous_block}\n\n"
            "Evaluate the CURRENT draft with strict child-safety and language rules. "
            "Use evidence from the current draft. Re-check previous feedback and mark each "
            "prior item RESOLVED or NOT_RESOLVED. Do not repeat resolved items, contradict "
            "text that is present, or invent extra requirements. "
            "MANDATORY SPECIAL CHECKS: (1) A child must not independently enter a hazardous "
            "or unfamiliar area, travel alone, or do something risky; require a responsible "
            "adult, permission, and a safe procedure. (2) Every unusual creature in an "
            "unlikely setting must have a simple, explicit explanation. (3) The requested "
            "moral must be demonstrated by an actual choice and event made by the named child. "
            "(4) Setting, actions, tools, and solution must be causally coherent. "
            "(5) AUTOMATIC CHECKS must all pass. "
            "Also fill the CHECKLIST WITH EVIDENCE exactly as instructed in your system message."
        )
        feedback = message_text(await run_agent_with_retry(editor, task=review_task))
        trace.append(f"=== EDITOR: REVIEW {review_number + 1} (WORD COUNT: {actual_count}) ===\n{feedback}")
        score = editor_score(feedback)
        candidates.append({
            "title": title, "story": draft, "score": score,
            "problems": problems, "review": review_number + 1,
        })

        checks_pass, checklist_problems = checklist_ok(feedback, draft)
        editor_ok = editor_approved(feedback)
        inconsistent = inconsistent_revise_but_clean(feedback, draft)

        if (editor_ok or inconsistent) and not problems and checks_pass:
            approved = True
            if inconsistent:
                trace.append("=== WORKFLOW: REVISE without issues but clean checklist/score; treated as APPROVAL ===")
            break

        if editor_ok and (problems or not checks_pass):
            feedback += (
                "\n\nAUTOMATIC/CHECKLIST FAILURES (must fix):\n"
                + "\n".join(problems + checklist_problems)
            )
            trace.append("=== WORKFLOW: Editor approved, but automatic/checklist checks failed; revision required ===")
        elif problems or not checks_pass:
            feedback += (
                "\n\nAUTOMATIC/CHECKLIST FAILURES (must fix):\n"
                + "\n".join(problems + checklist_problems)
            )

        feedback_history.append(feedback)

        if review_number == max_revisions:
            best = max(
                candidates,
                key=lambda c: (not c["problems"], c["score"], c["review"]),
            )
            title, draft = best["title"], best["story"]
            trace.append(
                "=== WORKFLOW: NOT APPROVED; REVISION LIMIT REACHED. "
                f"THE BEST DRAFT (REVIEW {best['review']}, SCORE {best['score']}) "
                "WILL BE SENT TO STORYTELLER. ==="
            )
            break

        raw = message_text(await run_agent_with_retry(author, task=(
            "Revise your previous draft using the editor's feedback. Keep every user requirement "
            "and address each actionable correction. Preserve the requested main setting; make "
            "every change of location, travel method, ability, and solution clear and logically "
            "connected. Do not let a child enter hazardous or unfamiliar places, travel alone, "
            "or do risky things without a responsible adult, permission, and a safe procedure. "
            "Explain plausibly how unusual creatures belong in the setting. Demonstrate the "
            "requested moral through an actual choice and event made by the named child. "
            "Strictly follow child-safety rules and write entirely in Persian. "
            f"LENGTH: {length_text} (the previous draft had {actual_count} words).\n\n"
            f"ORIGINAL REQUEST:\n{request}\n\nPREVIOUS DRAFT:\n{draft}\n\n"
            f"EDITOR FEEDBACK:\n{feedback}\n\n"
            "Return the title line (عنوان: ...) and the complete revised story only."
        )))
        new_title, draft = split_title(raw)
        title = new_title or title
        trace.append(f"=== AUTHOR: REVISION {review_number + 1} ===\n" + raw)

    locked_names = story_character_names(draft, data)
    name_lock_text = ", ".join(locked_names) if locked_names else "No explicit character names detected"

    final_story = message_text(await run_agent_with_retry(storyteller, task=(
        "Narrate the selected story in polished, engaging Persian for read-aloud. "
        f"Editor approval status: {'APPROVED' if approved else 'NOT APPROVED; revision limit reached'}. "
        "Improve phrasing, rhythm, transitions and punctuation only. Preserve all facts, "
        "names, actions, dialogue meanings, causal links, sequence, solution, moral and ending "
        "exactly. The following names are LOCKED STRINGS: " + name_lock_text + ". "
        "Copy every locked name exactly as written; do not rename, translate, transliterate, "
        "replace, merge, split, or omit any of them. Do not change any other character name "
        "either. Improve only the wording around names. In particular, do not alter the "
        "requested setting or silently repair story logic by inventing events; preserve only "
        "what the selected story establishes. Do not add, remove, replace, summarize or "
        "shorten content; keep approximately the same length. Do not turn any unsafe child "
        "action into something admirable or recommended. Use no unnecessary English words. "
        "Follow strict child-safety rules. Return only the final narration.\n\nSELECTED STORY:\n" + draft
    )))
    _, final_story = split_title(final_story)

    missing_names = missing_character_names(draft, final_story, data)
    narration_problems = automatic_problems(final_story, length)
    fidelity = ""
    if not missing_names:
        fidelity = message_text(await run_agent_with_retry(editor, task=(
            "FINAL FIDELITY CHECK\n"
            f"LENGTH: {length_text}\n"
            "AUTOMATIC CHECKS ON THE NARRATION:\n"
            + ("\n".join(f"- {p}" for p in narration_problems) if narration_problems else "- passed")
            + f"\n\nSELECTED STORY:\n{draft}\n\nNARRATED VERSION:\n{final_story}"
        )))
        trace.append("=== EDITOR: FINAL FIDELITY CHECK ===\n" + fidelity)

    if missing_names:
        trace.append(
            "=== STORYTELLER NAME-PRESERVATION CHECK: FAILED ===\n"
            "Missing or changed locked name(s): " + ", ".join(missing_names) +
            "\nThe original selected draft is used unchanged to prevent character renaming."
        )
        final_story = draft
    else:
        trace.append("=== STORYTELLER NAME-PRESERVATION CHECK: PASSED ===\n" + name_lock_text)
        if narration_problems or not fidelity_ok(fidelity):
            trace.append(
                "=== STORYTELLER FIDELITY CHECK: FAILED ===\n"
                + "\n".join(narration_problems + ([] if fidelity_ok(fidelity) else ["Editor: " + fidelity]))
                + "\nThe original selected draft is used unchanged."
            )
            final_story = draft
        else:
            trace.append("=== STORYTELLER FIDELITY CHECK: PASSED ===")

    trace.append("=== STORYTELLER: FINAL NARRATION ===\n" + final_story)

    story_request = data["story_request"]
    child_age = data["child"].get("age")
    age_range = f"{max(2, child_age - 1)}-{child_age + 1}" if isinstance(child_age, int) else ""
    result = {
        "story_id": data.get("story_id", ""),
        "title": title or f"داستان {data['child'].get('first_name', 'کودک')}",
        "story": final_story,
        "moral": story_request.get("moral", ""),
        "age_range": age_range,
    }
    trace.append(f"=== WORKFLOW STATUS ===\nEditor approved: {approved}")
    trace.append(f"Maximum revisions allowed: {max_revisions}")
    trace.append(f"Final narration word count: {count_words(final_story)}")
    return result, trace