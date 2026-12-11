# Taxonomy

Version `1.0.1`. Generated from `taxonomy.yaml` by `python -m pipeline.schema --write`; edit that file, not this one.

## Regime (`regime`, one value)

Which era of quantum computing hardware does the work need or target?

- Judge by what the method needs to run, not by whether the paper uses the word. An algorithm that needs deep coherent circuits, oracles, QRAM, phase estimation or an asymptotic speed-up is fault-tolerant even if error correction is never mentioned.
- Use not-applicable only when the paper is not about running computations on quantum hardware (physics, foundations, sensing, communication, pure complexity or information theory).
- Use both only when the paper treats the two regimes explicitly, not as a compromise when unsure.

| Value | Definition | Example paper |
|---|---|---|
| **Fault-tolerant** `fault-tolerant` | Needs or builds error-corrected logical qubits (QEC codes, logical gates, magic states, algorithms with deep circuits or costed in T or Toffoli gates). | [How to factor 2048 bit RSA integers in 8 hours using 20 million noisy qubits](https://arxiv.org/abs/1905.09749) |
| **NISQ / near-term** `nisq` | Targets noisy devices without full error correction (variational algorithms, error mitigation, analogue simulators and annealers, shallow circuits on today's hardware). | [Quantum Computing in the NISQ era and beyond](https://arxiv.org/abs/1801.00862) |
| **Both** `both` | Explicitly addresses both regimes or the transition between them (early fault tolerance, partial error correction, cross-regime comparisons). | [Early Fault-Tolerant Quantum Computing](https://arxiv.org/abs/2311.14814) |
| **Not applicable** `not-applicable` | Not about running computations on quantum hardware. | [Quantum many-body scars](https://arxiv.org/abs/1711.03528) |

## Layer (`layer`, one value)

Does the work sit at the physical device or above it?

- hardware needs device-level content (device physics, fabrication, pulses, readout, laboratory apparatus).
- both needs a method whose result is shaped by one platform's constraints (native gates, connectivity, measured noise) or demonstrated on a device. Naming a platform as motivation is not enough; that stays software.

| Value | Definition | Example paper |
|---|---|---|
| **Hardware** `hardware` | Physical devices and their control (qubits, gates, readout, fabrication, device physics). | [Universal control of a six-qubit quantum processor in silicon](https://arxiv.org/abs/2202.09252) |
| **Algorithms / software** `software` | Algorithms, protocols, codes, compilers, complexity and information theory, independent of a specific device. | [Quantum singular value transformation and beyond: exponential improvements for quantum matrix arithmetics](https://arxiv.org/abs/1806.01838) |
| **Both** `both` | Co-design, or an algorithm or code demonstrated on or tailored in detail to a specific device. | [Quantum error correction below the surface code threshold](https://arxiv.org/abs/2408.13687) |
| **Neither** `neither` | Not about a quantum technology stack (general quantum physics, foundations, mathematical physics). | [Experimental loophole-free violation of a Bell inequality using entangled electron spins separated by 1.3 km](https://arxiv.org/abs/1508.05949) |

## Nature (`nature`, one value)

What kind of contribution is it?

- When two values fit, the first in this order wins: review, tooling-benchmark, experiment, application, theory.
- tooling-benchmark wins over experiment only when the tool, dataset or benchmark is the contribution; hardware runs that test a physics or algorithm claim are experiment.
- application needs results for a named problem from another domain (a specific molecule, material, dataset or market instance), not a generic algorithm motivated by that domain.

| Value | Definition | Example paper |
|---|---|---|
| **Review / perspective** `review` | Survey, tutorial, roadmap, perspective or lecture notes. | [Quantum algorithms: an overview](https://arxiv.org/abs/1511.04206) |
| **Tooling / benchmark** `tooling-benchmark` | Software package, dataset, benchmark suite or systematic benchmarking study. | [Stim: a fast stabilizer circuit simulator](https://arxiv.org/abs/2103.02202) |
| **Experiment** `experiment` | Reports new laboratory or hardware data, including runs on cloud quantum processors. | [Logical quantum processor based on reconfigurable atom arrays](https://arxiv.org/abs/2312.03982) |
| **Application** `application` | Applies quantum methods to a concrete problem from another domain and reports results for that problem. | [Elucidating Reaction Mechanisms on Quantum Computers](https://arxiv.org/abs/1605.03590) |
| **Theory** `theory` | Analytical or numerical theory (proofs, models, new algorithms or codes, simulations of physics) without new laboratory data. | [High-threshold and low-overhead fault-tolerant quantum memory](https://arxiv.org/abs/2308.07915) |
| **Other / not applicable** `other` | None of the above fits (a comment, an erratum, a historical note). |  |

## Research area (`research_area`, 1 to 3 values)

Which research areas does the paper contribute to? One to three, most important first.

- Tag areas the paper contributes to, not every topic it mentions or uses as a tool.
- Tag a hardware platform only when the work is specific to it (experiment on it, or theory built on its device model).
- Use other only when no listed area fits, and name the area in the keywords.

| Value | Definition | Example paper |
|---|---|---|
| **Quantum algorithms** `quantum-algorithms` | Design or analysis of quantum algorithms and subroutines (QSVT, phase estimation, quantum walks, variational algorithms). | [Quantum singular value transformation and beyond: exponential improvements for quantum matrix arithmetics](https://arxiv.org/abs/1806.01838) |
| **Error correction and fault tolerance** `error-correction` | QEC codes, decoders, logical gates, magic-state preparation, thresholds, fault-tolerant protocols. | [Surface codes: Towards practical large-scale quantum computation](https://arxiv.org/abs/1208.0928) |
| **Error mitigation** `error-mitigation` | Reducing the effect of noise without full error correction (zero-noise extrapolation, probabilistic error cancellation). | [Error mitigation for short-depth quantum circuits](https://arxiv.org/abs/1612.02058) |
| **Compilation and architecture** `compilation-architecture` | Circuit synthesis and optimisation, routing, scheduling, layouts, instruction sets, modular or distributed architectures. | [A Game of Surface Codes: Large-Scale Quantum Computing with Lattice Surgery](https://arxiv.org/abs/1808.02892) |
| **Resource estimation** `resource-estimation` | Quantified qubit, gate or runtime costs of running an algorithm on a target machine. | [Assessing requirements to scale to practical quantum advantage](https://arxiv.org/abs/2211.07629) |
| **Hardware, superconducting** `hardware-superconducting` | Superconducting circuits (transmons, fluxonium, cat qubits, circuit QED). | [Quantum error correction below the surface code threshold](https://arxiv.org/abs/2408.13687) |
| **Hardware, trapped ions** `hardware-trapped-ions` | Trapped-ion qubits and their control. | [Demonstration of the trapped-ion quantum-CCD computer architecture](https://arxiv.org/abs/2003.01293) |
| **Hardware, neutral atoms** `hardware-neutral-atoms` | Neutral-atom arrays, Rydberg gates, optical lattices used as processors or simulators. | [Probing many-body dynamics on a 51-atom quantum simulator](https://arxiv.org/abs/1707.04344) |
| **Hardware, photonics** `hardware-photonics` | Photonic and continuous-variable platforms, single-photon sources and detectors, integrated photonics. | [Quantum computational advantage using photons](https://arxiv.org/abs/2012.01625) |
| **Hardware, spins and semiconductors** `hardware-spins` | Semiconductor spin qubits, quantum dots, donors, colour centres used as qubits. | [Universal control of a six-qubit quantum processor in silicon](https://arxiv.org/abs/2202.09252) |
| **Hardware, other** `hardware-other` | Other platforms (topological and Majorana devices, molecules, mechanical and hybrid systems). | [InAs-Al hybrid devices passing the topological gap protocol](https://arxiv.org/abs/2207.02472) |
| **Control and characterisation** `control-characterisation` | Pulse engineering and optimal control, calibration, tomography, randomised benchmarking, noise spectroscopy. | [Robust randomized benchmarking of quantum processes](https://arxiv.org/abs/1009.3639) |
| **Quantum simulation** `quantum-simulation` | Simulating quantum systems on quantum hardware, digital or analogue (Hamiltonian simulation, state preparation, dynamics). | [Hamiltonian Simulation by Qubitization](https://arxiv.org/abs/1610.06546) |
| **Classical simulation methods** `classical-simulation` | Classical algorithms for quantum systems (tensor networks, Monte Carlo, stabiliser methods, neural quantum states). | [Simulating the Sycamore quantum supremacy circuits](https://arxiv.org/abs/2103.03074) |
| **Quantum machine learning** `quantum-machine-learning` | Learning with quantum models or data (quantum neural networks, kernels, learning theory), and machine learning applied to quantum tasks. | [Barren plateaus in quantum neural network training landscapes](https://arxiv.org/abs/1803.11173) |
| **Cryptography and QKD** `cryptography` | Quantum key distribution, quantum cryptographic protocols, post-quantum cryptography, quantum attacks on cryptosystems. | [Overcoming the rate-distance barrier of quantum key distribution without using quantum repeaters](https://arxiv.org/abs/1811.06826) |
| **Communication and networks** `communication-networks` | Quantum channels, repeaters, entanglement distribution, quantum internet, teleportation protocols. | [The quantum internet](https://arxiv.org/abs/0806.4195) |
| **Sensing and metrology** `sensing-metrology` | Quantum-enhanced measurement, clocks, magnetometry, interferometry, estimation theory. | [Quantum sensing](https://arxiv.org/abs/1611.02427) |
| **Quantum information theory** `information-theory` | Entanglement and resource theories, channel capacities, entropies, nonlocality as an information resource. | [Quantum resource theories](https://arxiv.org/abs/1806.06107) |
| **Complexity and computation theory** `complexity` | Complexity classes, query and communication complexity, quantum advantage arguments, hardness of classical simulation. | [MIP*=RE](https://arxiv.org/abs/2001.04383) |
| **Foundations** `foundations` | Interpretations, the measurement problem, contextuality, Bell tests, quantum reference frames, causality. | [Experimental loophole-free violation of a Bell inequality using entangled electron spins separated by 1.3 km](https://arxiv.org/abs/1508.05949) |
| **Many-body physics** `many-body-physics` | Phases, dynamics, thermalisation, scars, localisation, entanglement in many-body systems. | [Quantum many-body scars](https://arxiv.org/abs/1711.03528) |
| **Open systems and noise** `open-systems` | Decoherence, master equations, non-Markovian dynamics, dissipative engineering, noise models. | [Non-Markovian dynamics in open quantum systems](https://arxiv.org/abs/1505.01385) |
| **Quantum optics and AMO** `quantum-optics-amo` | Light-matter interaction, cavity and waveguide QED, cold atoms and molecules, optomechanics, not framed as a computing platform. | [Cavity optomechanics](https://arxiv.org/abs/1303.0733) |
| **Quantum thermodynamics** `thermodynamics` | Heat engines, quantum batteries, work extraction, fluctuation theorems in the quantum regime. | [The role of quantum information in thermodynamics --- a topical review](https://arxiv.org/abs/1505.07835) |
| **Molecular and chemical physics** `molecular-chemical-physics` | Quantum effects in molecules and in chemical or biological systems (spectroscopy, energy transfer, quantum biology), studied as physics rather than computed on a quantum computer. | [Functional quantum biology in photosynthesis and magnetoreception](https://arxiv.org/abs/1205.0883) |
| **Field theory and gravity** `field-theory-gravity` | Quantum field theory, holography, black-hole information, quantum aspects of gravity and cosmology. | [Bulk Locality and Quantum Error Correction in AdS/CFT](https://arxiv.org/abs/1411.7041) |
| **Mathematical physics** `mathematical-physics` | Mathematical structures and methods of quantum theory (operator algebras, integrability, spectral theory, semiclassics). | [Locality in Quantum Systems](https://arxiv.org/abs/1008.5137) |
| **Other** `other` | A research area not covered above. Name it in the keywords. |  |

## Application area (`application_area`, any number of values, often none)

Which computational problem class does the work apply quantum methods to? Empty when there is none.

- Tag only when the paper applies a quantum method to that problem class. A physics paper about molecules is not a chemistry application.
- An empty list is the normal answer for papers that are not about quantum computing applications.

| Value | Definition | Example paper |
|---|---|---|
| **Chemistry** `chemistry` | Molecular electronic structure, reaction mechanisms, molecular dynamics and spectroscopy. | [Even more efficient quantum computations of chemistry through tensor hypercontraction](https://arxiv.org/abs/2011.03494) |
| **Materials and condensed matter** `materials` | Properties of solids and lattice models as a computational target (Hubbard-type models, superconductors, magnets). | [Low Depth Quantum Simulation of Electronic Structure](https://arxiv.org/abs/1706.00023) |
| **High-energy and nuclear physics** `high-energy-nuclear` | Lattice gauge theories, scattering, nuclear structure as a computational target. | [Quantum Algorithms for Quantum Field Theories](https://arxiv.org/abs/1111.3633) |
| **Optimisation** `optimisation` | Combinatorial and continuous optimisation (QAOA, annealing, quantum-inspired solvers). | [A Quantum Approximate Optimization Algorithm](https://arxiv.org/abs/1411.4028) |
| **Machine learning** `machine-learning` | Classification, generative modelling, reinforcement learning and other learning tasks on classical data. | [Supervised learning with quantum enhanced feature spaces](https://arxiv.org/abs/1804.11326) |
| **Linear algebra** `linear-algebra` | Linear systems, eigenvalue and matrix-function problems posed as the end task. | [Quantum algorithm for solving linear systems of equations](https://arxiv.org/abs/0811.3171) |
| **Differential equations** `differential-equations` | Ordinary and partial differential equations, fluid dynamics, plasma and other classical dynamics. | [High-order quantum algorithm for solving linear differential equations](https://arxiv.org/abs/1010.2745) |
| **Search and sampling** `search-sampling` | Unstructured search, amplitude estimation, Monte Carlo and sampling tasks. | [Quantum speedup of Monte Carlo methods](https://arxiv.org/abs/1504.06987) |
| **Cryptanalysis** `cryptanalysis` | Factoring, discrete logarithms, lattice problems and other attacks on cryptosystems. | [Polynomial-Time Algorithms for Prime Factorization and Discrete Logarithms on a Quantum Computer](https://arxiv.org/abs/quant-ph/9508027) |
| **Finance** `finance` | Pricing, risk and portfolio problems. | [Option Pricing using Quantum Computers](https://arxiv.org/abs/1905.02666) |
| **Other** `other` | A concrete application not covered above. Name it in the keywords. |  |

## Impact field (`impact_field`, any number of values, often none)

Which sector outside quantum science would benefit if the work succeeds? Empty unless the paper says so.

- Tag a sector only when the paper ties its result to it: the abstract or the conclusions state that use, or the system, data set or problem instance studied comes from that sector. Do not infer it from the method.
- A mention in the introduction alone does not count. Neither do the authors' affiliation or funding, or a textbook or toy model.
- A field of basic science is not a sector: a paper aimed at gravitational-wave astronomy, neuroscience or particle physics gets no impact field. Use other only for an economic or societal sector that is missing from the list.
- A paper whose subject is a protocol for keeping communication or data secure (key distribution, secure direct communication, quantum-safe cryptography) gets cybersecurity, including theory and security proofs. Add telecommunications only when the paper deals with deployment on real links or networks.
- Clinical and healthcare uses go under other, with "healthcare" in the keywords. Medical imaging stays under navigation-sensing. drug-design is for pharmaceutical chemistry and biomolecules.
- An empty list is the normal answer for most papers.

| Value | Definition | Example paper |
|---|---|---|
| **Drug design and life sciences** `drug-design` | Pharmaceutical chemistry, biomolecules, enzymes. | [Reliably assessing the electronic structure of cytochrome P450 on today's classical computers and tomorrow's quantum computers](https://arxiv.org/abs/2202.01244) |
| **Batteries and energy** `batteries-energy` | Battery materials, catalysis for energy, photovoltaics, fusion, power grids. | [Simulating key properties of lithium-ion batteries with a fault-tolerant quantum computer](https://arxiv.org/abs/2204.11890) |
| **Materials and chemicals industry** `materials-industry` | Industrial catalysts, fertilisers, polymers, alloys, superconductors for technology. | [Quantum computing enhanced computational catalysis](https://arxiv.org/abs/2007.14460) |
| **Cybersecurity** `cybersecurity` | Security of communications and data, migration to quantum-safe cryptography. | [Advances in Quantum Cryptography](https://arxiv.org/abs/1906.01645) |
| **Telecommunications** `telecommunications` | Network infrastructure, fibre and satellite links, timing distribution. | [Satellite-to-ground quantum key distribution](https://arxiv.org/abs/1707.00542) |
| **Finance** `finance` | Banking, insurance, trading. | [Quantum computing for Finance: state of the art and future prospects](https://arxiv.org/abs/2006.14510) |
| **Logistics and operations** `logistics` | Routing, scheduling, supply chains, manufacturing planning. | [A Hybrid Solution Method for the Capacitated Vehicle Routing Problem Using a Quantum Annealer](https://arxiv.org/abs/1811.07403) |
| **Computing and AI** `computing-ai` | Classical computing and AI industry (accelerators, data-centre workloads, model training). | [Quantum Machine Learning](https://arxiv.org/abs/1611.09347) |
| **Navigation, imaging and sensing** `navigation-sensing` | Inertial navigation, medical and geophysical imaging, precision timing. | [Quantum sensing](https://arxiv.org/abs/1611.02427) |
| **Climate and environment** `climate-environment` | Weather and climate modelling, carbon capture, environmental monitoring. | [Quantum technologies for climate change: Preliminary assessment](https://arxiv.org/abs/2107.05362) |
| **Aerospace and engineering** `aerospace-engineering` | Fluid dynamics, structural design and other engineering simulation. | [Quantum computing for fluids: where do we stand?](https://arxiv.org/abs/2307.05157) |
| **Other** `other` | A sector not covered above. Name it in the keywords. |  |
