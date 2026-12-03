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

The agreed target runtime direction is **Cloud-primary with Local AI as a fallback**, but Cloud deployment is a later stage, not the starting point for AI development.

Before deploying to paid Cloud infrastructure, the team must first:
1. Experiment with candidate models, Evaluation, RAG, Embeddings, justified Fine-tuning/LoRA, and Benchmarking on Kaggle and/or Google Colab.
2. Validate a stable primary model/system on representative SYNTRA tasks.
3. Complete and evaluate the self-hosted RAG and embedding pipeline.
4. Build and successfully test the Local AI fallback for essential supported tasks.
5. Confirm that no external hosted AI API is called anywhere in the SYNTRA AI response path.

Only after this readiness gate passes should the validated primary model be deployed to the self-hosted Cloud Serverless runtime.

The verified primary local development target is:

- Dell G15 5520
- Intel Core i7-12700H
- 16 GB DDR5-4800 RAM
- NVIDIA RTX 3050 Laptop GPU
- 4 GB VRAM
- Intel Iris Xe integrated GPU

The RTX 3050 Laptop GPU is available, but its 4 GB VRAM places practical constraints on local model size and inference configuration. Local compatibility must be tested rather than assumed.

### 6.1 Kaggle / Google Colab — Required Pre-Deployment Experimentation Stage

Kaggle and Google Colab are the first-choice environments for model research and pre-deployment validation. Before paying for Cloud GPU runtime, use them for:

- candidate model research, comparison, selection, and configuration
- evaluation datasets and quality testing
- self-hosted embedding-model experiments and embedding generation
- RAG development, retrieval tuning, and context-grounding tests
- Fine-tuning/LoRA experiments only when justified by evaluation and available data
- benchmarking memory/VRAM use, latency, tokens per second, context capacity, stability, throughput where practical, and response quality

Do not call external hosted AI APIs for these experiments. Run model inference, embedding generation, and retrieval components using models and software that the team controls.

Do not rent or keep paid Cloud GPUs running for routine experimentation. Kaggle/Colab are for experimentation and pre-deployment validation; they are not the final always-available runtime environment. Their runtime limits and hardware availability must be taken into account.

### 6.2 Cloud Runtime — Serverless After Validation

The initial economical Cloud deployment candidate is **RunPod Serverless** for hosting our own selected model and inference service.

Initial candidate configuration:
- NVIDIA L4 GPU
- 24 GB VRAM
- Serverless execution with scale-to-zero when no workers are needed
- Start with a single worker and increase concurrency only when measured demand requires it

This candidate must not be provisioned for routine model experimentation. First validate the model/system on Kaggle/Colab and successfully test the Local fallback. Only then proceed to Cloud deployment.

RunPod and L4 are not permanent provider/hardware commitments. Benchmark model compatibility, quantization, context length, cold-start behavior, latency, throughput, and response quality before deployment approval.

### 6.3 Usage-Based Billing and Cost Controls

The expected Serverless operating model is **pay-as-you-go**, not a fixed monthly GPU subscription or a predetermined monthly spend.

With RunPod Flex workers:
- Workers scale down to zero when there are no requests.
- GPU compute is billed while a worker is running, including model-loading cold starts, request processing, and configured idle timeout.
- A fully scaled-down worker does not incur GPU compute charges.
- Storage and other separately billed resources may still incur charges when GPU workers are stopped.

Actual monthly cost depends on real request volume, model size and loading time, worker configuration, concurrency, and storage usage. Measure consumption before setting any project spending cap. Optional spend limits and alerts are safety controls, not expected monthly bills.

### 6.4 Local AI Fallback — Must Be Tested Before Cloud Activation

A suitable local model must remain supported as a fallback, subject to the laptop's RAM/VRAM and performance constraints.

The Local fallback must be implemented and successfully tested for essential supported SYNTRA AI tasks before activating the Cloud model as the primary runtime. Verify that it can operate without Cloud inference or external AI APIs.

It is not required to match the primary Cloud model's quality, context capacity, or throughput, but it must provide a real, tested fallback path rather than a placeholder or unverified design.

### 6.5 Provider and Model Portability

The architecture must not be permanently tied to RunPod, a specific GPU, or a specific model. RunPod Serverless and L4 are initial post-validation candidates only. The provider and hardware can change after benchmarking, cost review, or operational testing.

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

## 8. No External AI APIs — SYNTRA Builds and Controls Its Own AI System

SYNTRA must not use external hosted AI APIs to generate answers or any other AI-powered content. This is a strict runtime constraint, not merely a preference to avoid mandatory commercial APIs.

Do not call third-party hosted APIs for:
- LLM answer generation, chat, explanations, tutoring, troubleshooting, or recommendations
- embeddings or embedding generation
- reranking, retrieval intelligence, or managed RAG
- any other AI inference used to produce a SYNTRA response

The team will build and control the SYNTRA-specific AI system: data pipeline, instructions, Knowledge/RAG, embedding and retrieval pipeline, Context Builder, inference integration, response validation, and evaluation.

We may use suitable open-weight pretrained models and open-source libraries/frameworks as downloadable building blocks, provided that we run and control them ourselves. Using an open-weight model is not the same as sending prompts to an external AI API.

The current default is not to train a foundation LLM from scratch. Instead, build our own SYNTRA-specific AI system around an evaluated base model and our own data, RAG, instructions, evaluation, and justified customization. Training a foundation model from scratch would require a separate explicit decision, feasibility study, data plan, and compute budget.

A rented Cloud GPU provider supplies compute infrastructure only. SYNTRA deploys and operates its own model weights and inference service. No provider-managed AI-answer API or third-party inference endpoint may become a SYNTRA runtime dependency.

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

`Kaggle / Colab: Models + Embeddings + RAG + Evaluation + Benchmarking`

↓

`Select and Validate a Stable Primary AI System`

↓

`Build and Successfully Test the Local AI Fallback`

↓

`Cloud Activation Readiness Gate`

↓

`Deploy Validated Primary Model to Self-Hosted Cloud Serverless`

↓

`Cloud-Primary Runtime + Local Fallback`

↓

`Simulation Engine Integration`

↓

`Validated Simulation-Derived Dataset`

↓

`Continuous Evaluation and Optimization`

↓

`Fine-Tuning Only If Justified`

This direction allows AI work to progress in parallel with the rest of SYNTRA while ensuring paid Cloud deployment happens only after pre-deployment validation and successful Local fallback testing. The Simulation Engine remains the authoritative networking layer.

## 11. Important Constraints

Future AI work should preserve these principles:

- Do not make the LLM responsible for deterministic network simulation.
- Do not wait for the entire application to be complete before preparing AI infrastructure and data.
- Do not tightly couple Unity to a specific model/provider.
- Do not assume a specific model is permanently selected before evaluation.
- Do not start fine-tuning without a clear technical justification and evaluation strategy.
- Do not treat unvalidated synthetic data as Simulation Engine ground truth.
- Do not use external hosted AI APIs for any SYNTRA AI response, embedding, reranking, or RAG operation.
- Do not deploy paid Cloud runtime before Kaggle/Colab validation and successful Local fallback testing.
- Do not claim implementation or dataset completion without evidence.
- Do not leave paid GPU resources running when they are not needed.
- Do not treat the initial L4 GPU evaluation choice as a permanent hardware decision or assume a fixed monthly Serverless compute cost.

## Final Direction

SYNTRA will build and control its own AI system and data pipeline, using a suitable evaluated open-weight base model and SYNTRA-specific data, instructions, Knowledge/RAG, embeddings, retrieval, inference integration, and response validation. No external hosted AI API may be used to generate SYNTRA answers, explanations, embeddings, or other AI responses.

All model research, Evaluation, RAG, Embeddings, justified Fine-tuning/LoRA experiments, and Benchmarking must first be performed on Kaggle and/or Google Colab. The primary model/system must demonstrate stable and efficient behavior on representative SYNTRA tasks, and the Local AI fallback must be implemented and successfully tested before paid Cloud deployment.

After this readiness gate, the target runtime is Cloud-primary with Local fallback. RunPod Serverless with an L4 GPU is an initial economical deployment candidate only; the model, provider, and GPU remain subject to benchmark results and cost review. Serverless usage is pay-as-you-go, with no fixed monthly GPU spend assumed.

As the deterministic Simulation Engine becomes stable, it will be used to generate validated project-specific networking data. The Simulation Engine remains the authority for network behavior and simulation outcomes.

This document is the current strategic reference for the future SYNTRA AI direction. Current task specifications remain authoritative for implementation scope.

SYNTRA will build its AI infrastructure and data pipeline progressively, starting with a baseline model and a Knowledge/RAG approach. The agreed runtime strategy is Cloud-first: a cloud-hosted model is the primary AI runtime, initially evaluating RunPod Serverless with an L4 GPU as an economical starting point. Local AI remains a fallback for essential assistance when cloud inference is unavailable. Kaggle and Google Colab support experimentation, while the model, provider, and GPU selection remain subject to benchmark results and cost review.

As the deterministic Simulation Engine becomes stable, it will be used to generate validated project-specific networking data. The Simulation Engine remains the authority for network behavior and simulation outcomes.

This document is the current strategic reference for the future SYNTRA AI direction. Current task specifications remain authoritative for implementation scope.
