# Implementation Roadmap

This roadmap breaks down the product evolution into verifiable, incremental phases. We are currently executing **Phase 1**.

## Phase 1: Existing Product Quality (CURRENT)
- [ ] Complete repository audit and architecture documentation.
- [ ] Fix known critical bugs (e.g., Identifier 'Collections' bug).
- [ ] Frontend: Polish Dashboard (Step indicators, topic card styling, motivation tags).
- [ ] Frontend: Polish Problem Workspace (Mobile responsiveness, tab truncation).
- [ ] Frontend: API resilience (Handle 401s, implement retry logic, parse errors safely).
- [ ] Frontend: Progress Page enhancements (Topic mastery bars, stat counters).
- [ ] Testing: Establish baseline test coverage for execution engine.

## Phase 2: Learning Intelligence
- [ ] Implement robust "Next Best Action" algorithm.
- [ ] Update Database schema to track granular attempt metrics (time spent, hint index used, manual vs AI help).
- [ ] Refine AI Context Builder to inject user's past mistakes into the LLM context.
- [ ] Implement progressive mastery levels (Exposure -> Practice -> Proficiency -> Mastery).

## Phase 3: Product Experience
- [ ] Build User Onboarding flow (capture goals, experience, time availability).
- [ ] Overhaul Dashboard to centralize the "Next Best Action" and active roadmaps.
- [ ] Implement structured Learning Roadmaps (prerequisite-driven graph).
- [ ] Upgrade visual hierarchy and component library across all pages (Design System adherence).

## Phase 4: Production Transformation
- [ ] Migrate authentication to Firebase Auth.
- [ ] Migrate local SQLite to managed PostgreSQL.
- [ ] Isolate code execution engine into a containerized microservice (Cloud Run / AWS Lambda).
- [ ] Finalize CI/CD pipelines and deployment infrastructure.

## Phase 5: Career Ecosystem
- [ ] Implement "Interview Mode" (timed, strict, no hints allowed).
- [ ] Develop achievement systems and skill trees.
- [ ] Optional: Resume integration or exportable portfolio of mastery.
