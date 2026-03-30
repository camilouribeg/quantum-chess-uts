# Quantum Chess Project Plan Guidelines

## Deadlines

- Project due: 2:00 pm, 1 Apr 2026
- Weight: 20% of final grade
- This assessment is Phase 1 of the final project
- This phase is for design and planning only, not full game development

## Purpose

The goal of this assessment is to ensure that:

- The group has a clear, feasible, and genuinely quantum game concept
- Roles and responsibilities are explicitly agreed upon
- There is a realistic plan to execute the project in Phase 2

Strong planning in Phase 1 is intended to make the final project easier to execute.

## Required Sections

The submission must include one Google Document containing:

### 1. Game Concept & Learning Goal

- A clear description of the game mechanics and player experience
- The specific quantum concept(s) the game is built around
- A brief explanation of why the game requires quantum mechanics

### 2. Quantum Design Sketch

- High-level description of the quantum system (number of qubits, structure, measurements)
- Conceptual circuit diagrams or algorithm sketches
- Where and how quantum effects influence gameplay outcomes
- Hand-drawn diagrams are acceptable if neat and legible

### 3. Technical Plan

- Tools and frameworks to be used (must include Quokka)
- How quantum programs will be dynamically generated and executed during gameplay
- Division between classical game logic and quantum routines
- Expected challenges or technical risks

### 4. Initial Quantum Prototype

The prototype must:

- Use programmatically generated QASM, not a fixed hard-coded circuit
- Execute on Quokka
- Demonstrate at least one core quantum mechanic intended for the final game
- Clearly show how classical game state influences quantum circuit construction or execution

The prototype does not need graphics, polish, or full gameplay. Its purpose is to prove the idea is technically feasible.

### 5. Team Roles & Responsibilities

- Names and student numbers of all group members
- Clearly defined roles
- A short justification for each role assignment

### 6. Milestone Timeline

- A week-by-week plan from Phase 1 to final submission
- Internal deadlines and integration points
- Preparation plan for the final presentation

## Submission Instructions

- Set permission to "Anyone with link" as Viewer
- Submit a single link via email
- Email subject: `Intro to QC Plan Group [group_number]`

## Rubric

### Concept & Quantum Integration

- 0 pts: Game idea is vague, mostly classical, or quantum is superficial or decorative
- 3 pts: Game concept is clear, but the role of quantum mechanics is limited or weakly justified
- 6 pts: Clear, original game concept where quantum mechanics is essential to gameplay and outcomes

### Technical Design & Quantum Prototyping

- 0 pts: No working quantum prototype, or circuits are fixed and hard-coded
- 4 pts: Prototype executes on Quokka but uses mostly static or minimally parameterized circuits
- 8 pts: Working prototype that dynamically generates and executes QASM on Quokka, with quantum behavior meaningfully influenced by game state or player input

### Team Structure & Project Planning

- 0 pts: Roles unclear or missing; little evidence of coordinated planning
- 3 pts: Roles defined but weakly justified; timeline lacks realism or detail
- 6 pts: Clear, justified team roles and a coherent, realistic execution plan with well-defined milestones
