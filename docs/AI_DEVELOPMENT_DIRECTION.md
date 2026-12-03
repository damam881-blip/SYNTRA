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

The agreed runtime direction is **Cloud-first with Local AI as a fallback**.

Cloud AI is the default primary runtime for SYNTRA because it gives the project access to stronger models and more capable inference hardware without being constrained by the local development laptop.

Local AI remains a fallback path for essential AI assistance when the cloud runtime is unavailable or unreachable. The fallback model may have more limited capabilities than the primary cloud model; equivalent output quality is not assumed.

The verified primary local development target is:

- Dell G15 5520
- Intel Core i7-12700H
- 16 GB DDR5-4800 RAM
- NVIDIA RTX 3050 Laptop GPU
- 4 GB VRAM
- Intel Iris Xe integrated GPU

### 6.1 Cloud Runtime: Serverless First

The initial economical deployment strategy is to evaluate **RunPod Serverless** for the primary cloud inference runtime.

The starting benchmark candidate is:

- NVIDIA L4 GPU
- 24 GB VRAM
- Serverless execution with scale-to-zero when no workers are needed
- Start with a single worker and increase concurrency only when measured demand requires it

This is an initial evaluation target, not a permanent GPU or provider commitment. The model, quantization, context length, cold-start behavior, latency, throughput, and response quality must be benchmarked before final selection.

For a scheduled demonstration with predictable usage, a time-limited dedicated GPU Pod may be compared with Serverless. It should be stopped when it is no longer required.

### 6.2 Usage-Based Billing and Cost Controls

The expected Serverless operating model is **pay-as-you-go**, not a fixed monthly GPU subscription or a predetermined monthly spend.

With RunPod Flex workers:

- Workers scale down to zero when there are no requests.
- GPU compute is billed per second while a worker is running.
- Billable runtime includes model-loading cold starts, request processing, and the configured idle timeout before the worker stops.
- A fully scaled-down worker does not incur GPU compute charges.
- Storage and other separately billed resources may still incur charges even when GPU workers are stopped.

Actual monthly cost therefore depends on real request volume, model size and loading time, worker configuration, concurrency, and storage usage. We should measure consumption during testing instead of assuming a USD 20 monthly cost.

Configure optional spend limits, balance notifications, or alerts where supported. Set an explicit project spending cap only when the team decides on one; it is a safety control, not the expected monthly bill.

### 6.3 Kaggle / Google Colab

Use free cloud GPU environments for:

- model experimentation
- research
- evaluation
- embeddings
- RAG experiments
- fine-tuning/LoRA experiments when justified
- benchmarking

These environments are research/experimentation resources, not mandatory permanent runtime infrastructure.

### 6.4 Local AI Fallback

A suitable local model should remain supported as a fallback option where practical, subject to the laptop's RAM/VRAM and performance constraints.

The local fallback should cover the essential supported assistance path where feasible. It is not required to match the primary cloud model's quality, context capacity, or throughput.

### 6.5 Provider and Model Portability

The architecture must not be permanently tied to RunPod, a specific GPU, or a specific model.

RunPod Serverless and L4 are the initial economical evaluation choices only. The provider and hardware can change after benchmarking, cost review, or operational testing.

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
- Runtime selection and cloud-to-local fallback handling

Conceptually:

`SYNTRA Backend → AI Gateway → Model/Provider Abstraction → Cloud AI (Primary)`

`                                                         ↘ Local AI (Fallback)`

The Unity application and deterministic Simulation Engine should not become coupled to a specific AI model or provider.

## 8. No Mandatory Commercial AI API

SYNTRA should not introduce a mandatory dependency on a commercial hosted AI API without explicit project approval.

The preferred cloud direction is to run a selected model on rented GPU infrastructure where technically and economically appropriate. External model APIs may be evaluated separately, but must not become an unapproved mandatory dependency.

The architecture must remain provider-agnostic and should not silently depend on a single commercial AI API.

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

Cloud-to-local fallback behavior should be explicit and observable. The system should handle cloud unavailability, timeouts, and failed requests without silently presenting a weaker fallback response as though it came from the primary model.

## 10. Development Sequence

The overall direction is:

`AI Infrastructure + Data Contracts`

↓

`Knowledge / Instructions / Synthetic Scenarios / Evaluation Data`

↓

`Baseline Model + RAG`

↓

`Benchmark Cloud and Local Runtime Options`

↓

`Cloud-first Runtime Integration + Local Fallback`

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
- Do not leave paid GPU resources running when they are not needed.
- Do not treat the initial L4 GPU evaluation choice as a permanent hardware decision or assume a fixed monthly Serverless compute cost.

## Final Direction

SYNTRA will build its AI infrastructure and data pipeline progressively, starting with a baseline model and a Knowledge/RAG approach. The agreed runtime strategy is Cloud-first: a cloud-hosted model is the primary AI runtime, initially evaluating RunPod Serverless with an L4 GPU as an economical starting point. Local AI remains a fallback for essential assistance when cloud inference is unavailable. Kaggle and Google Colab support experimentation, while the model, provider, and GPU selection remain subject to benchmark results and cost review.

As the deterministic Simulation Engine becomes stable, it will be used to generate validated project-specific networking data. The Simulation Engine remains the authority for network behavior and simulation outcomes.

This document is the current strategic reference for the future SYNTRA AI direction. Current task specifications remain authoritative for implementation scope.
