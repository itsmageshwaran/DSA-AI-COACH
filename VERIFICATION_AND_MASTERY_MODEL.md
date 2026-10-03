# DSA AI COACH — VERIFICATION AND MASTERY MODEL

## 1. Overview
To preserve pedagogical integrity, DSA AI Coach distinguishes between code independently verified by the platform and completion claims made by users externally. This model ensures that calculated mastery reflects mathematically proven understanding, while still tracking overall engagement activity for externally completed problems.

## 2. Verification Types

### `INTERNAL_EXECUTION`
* **Definition:** Code that was successfully compiled, executed, and tested against all hidden cases within the DSA AI Coach sandbox environment.
* **Evidence Level:** High. It represents proven, independent problem-solving.
* **XP / Achievements:** Full XP and verified-execution achievements are awarded.
* **Mastery Contribution:** Counts fully (100% weight) toward Concept Mastery.

### `USER_CONFIRMED_COMPLETION`
* **Definition:** A manual declaration by the user that they completed the problem externally (e.g., via the LeetCode Companion extension).
* **Evidence Level:** Low. Relies strictly on self-reporting.
* **XP / Achievements:** Awards partial Activity XP (e.g., 20% of base) but does **not** grant execution-based achievements.
* **Mastery Contribution:** Does **not** contribute to Concept Mastery score (0% weight). It merely marks the problem as "completed" for progress-tracking purposes in the UI.

### `AUTHORIZED_EXTERNAL_VERIFICATION` (Future)
* **Definition:** Completion verified via official OAuth connection with the external platform API.
* **Evidence Level:** High.
* **XP / Achievements:** Full XP and achievements (similar to `INTERNAL_EXECUTION`).
* **Mastery Contribution:** Full weight (100%).

## 3. Mastery Calculation Methodology
The Concept Mastery algorithm (`get_concept_mastery`) will be updated from simple completion ratios to an evidence-aware formula:

* **Old Calculation:** `(Total Lessons with ANY Completed Progress) / (Total Concept Lessons)`
* **New Calculation:** `(Total Lessons with INTERNAL_EXECUTION or AUTHORIZED_EXTERNAL_VERIFICATION) / (Total Concept Lessons)`

Activity completion (such as `USER_CONFIRMED_COMPLETION`) will appear on the dashboard progress bars as "Finished", but the deep *Mastery Ring/Score* will explicitly measure verified execution.

## 4. XP and Achievements
- **Activity Rewards:** General progression XP. Awarded to all completions.
- **Mastery Rewards:** Execution badges and specific concept trophies. Only awarded when `verification_type` is `INTERNAL_EXECUTION`.
