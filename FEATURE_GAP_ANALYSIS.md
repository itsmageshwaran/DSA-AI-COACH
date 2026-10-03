# Feature Gap Analysis

## 1. Current State (MVP)
The current application successfully proves the core technical loop:
- Users can log in (JWT).
- The dashboard displays basic stats.
- The Problem Workspace allows writing Python code, running it locally against hidden test cases, and submitting it.
- The AI Mentor provides Socratic hints and reviews via WebSocket streaming.
- A LeetCode companion extension securely bridges local problems with LeetCode.

## 2. Identified Gaps vs. World-Class Product Vision

### A. Onboarding & Personalization
- **Gap:** Currently, users log in and immediately see a generic dashboard.
- **Need:** A personalized onboarding flow capturing user experience, goals (interviews vs. university), and time commitment.

### B. Dashboard & Next Best Action
- **Gap:** The dashboard is a basic aggregation of data without a clear pedagogical directive.
- **Need:** A "Next Best Action" engine. The dashboard must clearly state what the user should learn, practice, or revise today.

### C. Mastery Engine & Analytics
- **Gap:** Progress is measured simply by "problems solved."
- **Need:** A nuanced mastery model tracking hints used, attempts before success, and time spent. Distinguish between 'Exposure', 'Proficiency', and 'Mastery'.

### D. Learning Roadmaps
- **Gap:** Topics are a flat list. 
- **Need:** Structured, prerequisite-driven learning paths (Fundamentals -> Core DSA -> Advanced Patterns).

### E. AI Intelligence
- **Gap:** The AI acts as a great reviewer but lacks deep memory of the user's historical struggles.
- **Need:** Context-aware coaching that remembers past mistakes across different problems.

### F. Gamification
- **Gap:** Basic streaks exist, but they lack depth.
- **Need:** Meaningful skill trees, achievements tied to actual learning milestones (e.g., "Solved 5 consecutive problems without hints"), and revision quests.
