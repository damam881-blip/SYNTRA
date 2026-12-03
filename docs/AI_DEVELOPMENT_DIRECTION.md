# SYNTRA AI Development Direction

## Purpose

This document defines the agreed long-term direction for the SYNTRA AI system.

It is architectural guidance for future AI development. It does not automatically expand the scope of any current task. Each implementation must continue to follow the relevant approved task specification.

## 1. Role of AI in SYNTRA

SYNTRA AI will support:

- Networking education and explanations
- Troubleshooting assistance
- Interpretation of network configurations and topology
- Explanation of simulation results
- Practice and learning support
- Recommendations where appropriate

The AI is a supporting intelligence layer, not a replacement for SYNTRA's deterministic networking logic.

## 2. Simulation Engine Is the Source of Truth

The deterministic Network Simulation Engine remains the authoritative source for network behavior and simulation results.

The AI may explain, interpret, and provide guidance based on those results.

The AI must not:

- invent network behavior
- override Simulation Engine results
- modify authoritative simulation outcomes
- claim a different result from the Simulation Engine

The intended relationship is:

`Simulation Engine = authoritative network behavior`

`AI = explanation, tutoring, troubleshooting, and assistance`

## 3. AI Data Pipeline Starts Independently

AI development does not need to wait for the Frontend, Backend, Database, and Simulation Engine to be completely finished.

The AI data pipeline will be prepared progressively and independently through:

1. **Data Contracts** — stable schemas for AI-related data.
2. **Knowledge Base** — structured networking knowledge for the Knowledge/RAG layer.
3. **Instruction Dataset** — examples defining desired SYNTRA AI behavior.
4. **Synthetic Network Scenarios** — topology, configuration, question, expected behavior, and explanation examples.
5. **Evaluation Dataset** — representative tests for accuracy, reliability, and response quality.

Initial AI datasets should remain logically independent from the application's evolving database schema so AI development is not blocked by backend/database changes.

## 4. Simulation-Derived Data

When the Simulation Engine is sufficiently stable, the scenario-generation pipeline should be connected to it.

The intended flow is:

`Scenario Generator → Simulation Engine → Deterministic Result → Validated Dataset`

The resulting simulation-derived data will provide project-specific ground truth for AI evaluation and future model improvement.

The project must not claim that simulation-derived datasets exist until they have actually been generated and validated by the Simulation Engine.

## 5. Model Development Strategy

The initial approach is:

`Dataset Preparation → Baseline Model → RAG/Knowledge Integration → Evaluation → Improvement`

We will not train an LLM from scratch as the default approach.

Fine-tuning or LoRA will only be considered if evaluation demonstrates a specific need and suitable data is available.

Networking knowledge should primarily be handled through the Knowledge/RAG layer rather than automatically being embedded into model weights.

## 6. Compute and Runtime Strategy

The verified primary local development target is:

- Dell G15 5520
- Intel Core i7-12700H
- 16 GB DDR5-4800 RAM
- NVIDIA RTX 3050 Laptop GPU
- 4 GB VRAM
- Intel Iris Xe integrated GPU

Compute resources will be used according to the stage of development:

### Kaggle / Google Colab

Use free cloud GPU environments for:

- model experimentation
- research
- evaluation
- embeddings
- RAG experiments
- fine-tuning/LoRA experiments when justified
- benchmarking

These environments are research/experimentation resources, not mandatory permanent runtime infrastructure.

### Cloud GPU

A rented cloud GPU may be used when stronger computation is needed for:

- stronger model experiments
- performance testing
- integration validation
- final demonstration/runtime testing where appropriate

The architecture should not be permanently tied to one cloud provider.

### Local AI

A suitable local model should remain supported as a fallback option where practical, subject to the laptop's RAM/VRAM and performance constraints.

The current direction therefore allows a stronger cloud model to be the primary runtime when justified, with local AI available as a fallback.

## 7. Modular AI Architecture

The AI subsystem should use clear boundaries so that models and runtimes can be replaced without redesigning the rest of SYNTRA.

The intended architectural capabilities include:

- AI Gateway
- Model/Provider Abstraction
- Intent Handling
- Context Builder
- Knowledge/RAG Layer
- Retriever
- Response Validation

Conceptually:

`SYNTRA Backend → AI Gateway → Model/Provider Abstraction → Local or Cloud AI`

The Unity application and deterministic Simulation Engine should not become coupled to a specific AI model or provider.

## 8. No Mandatory Commercial AI API

SYNTRA should not introduce a mandatory dependency on a commercial hosted AI API without explicit project approval.

External services may be used for experimentation or controlled cloud inference where approved, but the architecture must remain provider-agnostic and should not silently depend on a single commercial AI API.

## 9. Reliability and Context

AI responses should be grounded in relevant SYNTRA context.

A future Context Builder may combine:

- user question
- learning context
- topology information
- device configuration
- Simulation Engine result
- relevant retrieved networking knowledge

Response validation should be used where appropriate, especially to prevent AI responses from contradicting authoritative simulation results.

## 10. Development Sequence

The overall direction is:

`AI Infrastructure + Data Contracts`

↓

`Knowledge / Instructions / Synthetic Scenarios / Evaluation Data`

↓

`Baseline Model + RAG`

↓

`Simulation Engine Integration`

↓

`Validated Simulation-Derived Dataset`

↓

`Evaluation and Optimization`

↓

`Fine-Tuning Only If Justified`

This direction allows AI work to progress in parallel with the rest of SYNTRA while preserving the Simulation Engine as the authoritative networking layer.

## 11. Important Constraints

Future AI work should preserve these principles:

- Do not make the LLM responsible for deterministic network simulation.
- Do not wait for the entire application to be complete before preparing AI infrastructure and data.
- Do not tightly couple Unity to a specific model/provider.
- Do not assume a specific model is permanently selected before evaluation.
- Do not start fine-tuning without a clear technical justification and evaluation strategy.
- Do not treat unvalidated synthetic data as Simulation Engine ground truth.
- Do not introduce mandatory paid AI dependencies without explicit approval.
- Do not claim implementation or dataset completion without evidence.

## Final Direction

SYNTRA will build its AI infrastructure and data pipeline progressively, starting with a baseline model and a Knowledge/RAG approach. As the deterministic Simulation Engine becomes stable, it will be used to generate validated project-specific networking data. Kaggle and Google Colab will support experimentation, cloud GPU resources will be available for stronger models and final validation when needed, and local AI will remain a practical fallback.

This document is the current strategic reference for the future SYNTRA AI direction. Current task specifications remain authoritative for implementation scope.
