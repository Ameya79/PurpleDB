---
description: Enforce zero-assumed-knowledge first-principles pedagogy, comprehensive ground-up C++ curriculum, interactive step-through animations, and clean light-themed visual-first design in all architecture and educational documentation.
globs: ["**/*.html", "docs/**"]
---

# Visual-First First-Principles Pedagogy Invariant

When authoring architectural guides, conceptual explainers, or educational technical documentation:

1. **Strict Bottom-Up Pedagogy (Zero Assumed Knowledge)**:
   - Never use technical jargon (e.g., *garbage collector*, *heap*, *pointer*, *cache line*, *write amplification*, *tombstone*, *SIMD*, *cosine similarity*, *vtable*, *RAII*, *move semantics*) without introducing its absolute physical foundation first.
   - Start from atomic physical reality: what is a bit (voltage high/low), a byte (8 bits), RAM (numbered mailboxes), CPU (the calculator reading mailboxes), persistent storage (flash gates / magnetic platters), and program execution.
   - The reader must NEVER need to open a search engine to understand any single term. Every term must be defined in-place with intuitive physical analogies before it is used in architectural diagrams.

2. **Complete Ground-Up C++ Curriculum (Gently Taking, Not Throwing)**:
   - Teach C++ from absolute ground zero:
     - What is a variable? (A human-friendly label for a box in RAM).
     - Types & Sizes: `int` (4 bytes), `char` (1 byte), `float` (4 bytes), `double` (8 bytes), `uint64_t`.
     - Memory Addresses & Pointers: Explain memory as a street of numbered houses; a pointer is an index card with a house address written on it.
     - References (`&`): An alias or second name for the same box.
     - Structs & Classes: Bundling data together; explain padding, alignment, and physical memory layout.
     - The Life of an Object: Allocation -> Construction (constructor) -> Destruction (destructor).
     - The Stack vs. The Heap: Fast push/pop tray stack (stack pointer `RSP`, automatic lifetime) vs. dynamic warehouse (heap, `malloc`/`new`, arbitrary lifetime).
     - Garbage Collection vs. C++ RAII: Why Java/Go/Python use background GC janitors that pause execution ("Stop the World!") vs. C++ immediate, deterministic cleanup at scope exit with zero runtime pauses.
     - Modern Smart Pointers: Raw pointers vs `std::unique_ptr` (exclusive owner) vs `std::shared_ptr` (reference-counted).
     - Move Semantics & Zero-Copy: Why copying a 1GB vector takes 100ms while moving pointers takes 2 nanoseconds (`std::move`).
     - Standard Library Building Blocks: `std::vector` (internal pointer, capacity, size), `std::string` (SSO buffer), `std::unique_ptr`, `std::shared_mutex`.
     - Polymorphism & Vtables: Virtual functions, dynamic dispatch tables, and why they exist.
     - Zero-Copy Design: The `Slice` struct (pointer + length) and why zero-copy is the golden rule of high-performance databases.
     - C ABI: What an Application Binary Interface is, why C++ name mangling breaks across languages, and why `extern "C"` enables Python/Rust/Go bindings.

3. **Visuals & Animations First (Eliminate Text Walls)**:
   - Replace dense paragraphs with visual step-by-step animated diagrams, memory address grids, bit-level packet inspectors, and interactive state transitions.
   - Provide interactive "Step Through" controls (sliders, next/prev step buttons, interactive packet simulators) allowing users to see data flow through memory, disk, and CPU visually.

4. **Clean Light / White Editorial Design**:
   - Default to a clean, modern, high-contrast white/light theme (like Stripe, Brilliant.org, or Apple technical documentation): crisp dark typography, clear subtle borders, ample white space, and distinct accent colors. Avoid dark, cluttered, or "vibe coded" unreadable templates.

5. **Concrete Codebase Mapping**:
   - Connect every visual model directly to the exact file paths and C++ structs in the repository so the learner sees how the physical concept manifests in actual production code.

6. **Local Git Invariant**:
   - Never push changes, tags, or documentation to remote repositories (`git push`) unless the user explicitly requests a remote push. All commits remain strictly local.
