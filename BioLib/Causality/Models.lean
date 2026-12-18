import BioLib.Causality.Basic

/-!
# Concrete causal models and counterexamples

The theorems in `BioLib.Causality.Basic` are statements about *every* causal model. This
file exhibits specific models, which serves three purposes:

1. it proves that the axioms of `CausalModel` are satisfiable — the library is not
   vacuous;
2. it provides the counterexamples the library needs in order to refuse over-general
   conclusions (composition of single-node interventions, sign of a net effect,
   "the mediator carries everything");
3. it is the worked example the discovery engine instantiates when it has to check a
   candidate conclusion against a concrete mechanism.

The models are deliberately minimal and fully transparent: every value is computed from
the intervention by an explicit formula, so a reader can check the biology-relevant
conclusion without trusting the proof.
-/

namespace BioLib.Causality.Models

/-! ## The mediation family -/

/-- Nodes of the mediation family: treatment `x`, mediator `m`, outcome `y`. -/
inductive MedNode
  | x
  | m
  | y
  deriving DecidableEq, Repr

/-- Free values of the mediation family.

`m` follows `x`. `y` responds to `x` with coefficient `d` (the direct path) and to `m`
with coefficient `i` (the mediated path). `d = 0` is full mediation, `i = 0` is no
mediation, and both nonzero is partial mediation. -/
def medFree (d i : ℝ) (ρ : NodeIntervention MedNode) : MedNode → ℝ
  | .x => (ρ .x).getD 0
  | .m => (ρ .m).getD ((ρ .x).getD 0)
  | .y => d * (ρ .x).getD 0 + i * (ρ .m).getD ((ρ .x).getD 0)

@[simp] theorem medFree_x (d i : ℝ) (ρ : NodeIntervention MedNode) :
    medFree d i ρ .x = (ρ .x).getD 0 := rfl

@[simp] theorem medFree_m (d i : ℝ) (ρ : NodeIntervention MedNode) :
    medFree d i ρ .m = (ρ .m).getD ((ρ .x).getD 0) := rfl

@[simp] theorem medFree_y (d i : ℝ) (ρ : NodeIntervention MedNode) :
    medFree d i ρ .y = d * (ρ .x).getD 0 + i * (ρ .m).getD ((ρ .x).getD 0) := rfl

theorem mkVal_medFree_x (d i : ℝ) (ρ : NodeIntervention MedNode) :
    mkVal (medFree d i) ρ .x = (ρ .x).getD 0 := by
  unfold mkVal
  cases h : ρ .x <;> simp [h, medFree_x]

theorem mkVal_medFree_m (d i : ℝ) (ρ : NodeIntervention MedNode) :
    mkVal (medFree d i) ρ .m = (ρ .m).getD ((ρ .x).getD 0) := by
  unfold mkVal
  cases h : ρ .m <;> simp [h, medFree_m]

/-- The mediation family is a causal model for every pair of coefficients. -/
theorem medFree_inv (d i : ℝ) : ∀ (ρ : NodeIntervention MedNode) (n v : MedNode), v ≠ n →
    medFree d i (Function.update ρ n (some (mkVal (medFree d i) ρ n))) v = medFree d i ρ v := by
  intro ρ n v hvn
  cases n <;> cases v
  · exact absurd rfl hvn
  · simp [medFree_m, mkVal_medFree_x]
  · simp [medFree_y, mkVal_medFree_x]
  · simp [medFree_x]
  · exact absurd rfl hvn
  · simp [medFree_y, mkVal_medFree_m]
  · simp [medFree_x]
  · simp [medFree_m]
  · exact absurd rfl hvn

/-- The mediation model with direct coefficient `d` and mediated coefficient `i`. -/
def medModel (d i : ℝ) : CausalModel MedNode :=
  CausalModel.ofFree (medFree d i) (medFree_inv d i)

theorem medModel_val_x (d i : ℝ) (ρ : NodeIntervention MedNode) :
    (medModel d i).val ρ .x = (ρ .x).getD 0 := mkVal_medFree_x d i ρ

theorem medModel_val_m (d i : ℝ) (ρ : NodeIntervention MedNode) :
    (medModel d i).val ρ .m = (ρ .m).getD ((ρ .x).getD 0) := mkVal_medFree_m d i ρ

theorem medModel_val_y (d i : ℝ) (ρ : NodeIntervention MedNode) :
    (medModel d i).val ρ .y =
      (ρ .y).getD (d * (ρ .x).getD 0 + i * (ρ .m).getD ((ρ .x).getD 0)) := by
  change mkVal (medFree d i) ρ .y = _
  unfold mkVal
  cases h : ρ .y <;> simp [medFree_y]

/-- **Total effect of the mediation family**, in closed form. -/
theorem medModel_totalEffect (d i a b : ℝ) :
    (medModel d i).totalEffect .x .y a b = (d + i) * (b - a) := by
  unfold CausalModel.totalEffect
  rw [medModel_val_y, medModel_val_y]
  simp [clamp, free]
  ring

/-- **Direct effect of the mediation family**, in closed form: the direct path alone. -/
theorem medModel_naturalDirectEffect (d i a b : ℝ) :
    (medModel d i).naturalDirectEffect .x .m .y a b = d * (b - a) := by
  unfold CausalModel.naturalDirectEffect
  rw [medModel_val_y, medModel_val_y, medModel_val_m]
  simp [clamp, free]
  ring

/-- **Indirect effect of the mediation family**, in closed form: the mediated path alone. -/
theorem medModel_naturalIndirectEffect (d i a b : ℝ) :
    (medModel d i).naturalIndirectEffect .x .m .y a b = i * (b - a) := by
  unfold CausalModel.naturalIndirectEffect
  rw [medModel_val_y, medModel_val_y, medModel_val_m, medModel_val_m]
  simp [clamp, free]
  ring

/-- **Partial mediation exists**: a model in which both the direct and the indirect effect
    are nonzero, so "the mediator explains everything" is not forced by the formalism. -/
theorem partial_mediation_exists :
    ∃ (M : CausalModel MedNode) (a b : ℝ),
      M.naturalDirectEffect .x .m .y a b ≠ 0 ∧
      M.naturalIndirectEffect .x .m .y a b ≠ 0 := by
  refine ⟨medModel 1 2, 0, 1, ?_, ?_⟩
  · rw [medModel_naturalDirectEffect]; norm_num
  · rw [medModel_naturalIndirectEffect]; norm_num

/-- **A full mediator exists**: with no direct path, the direct effect vanishes, as the
    general theorem `full_mediation_direct_effect_zero` predicts. -/
theorem full_mediation_instance (i : ℝ) : (medModel 0 i).FullyMediates .x .m .y := by
  intro ρ ρ' c hρ hρ' hagree
  rw [medModel_val_y, medModel_val_y, hρ, hρ', hagree .y (by decide)]
  simp

/-- **An unmediated model exists**: with no mediated path the indirect effect vanishes, so
    the wiring alone never forces the mediator to carry part of the effect. -/
theorem no_mediation_instance (d a b : ℝ) :
    (medModel d 0).naturalIndirectEffect .x .m .y a b = 0 := by
  rw [medModel_naturalIndirectEffect]
  ring

/-- **Discriminating intervention.**

Two models can agree on every observational value and still disagree once a node is
clamped. Observation alone cannot separate them; the intervention can. -/
theorem discriminating_intervention_exists :
    ∃ (M₁ M₂ : CausalModel MedNode) (a : ℝ),
      (∀ v, M₁.val free v = M₂.val free v) ∧
      M₁.val (clamp free .x a) .y ≠ M₂.val (clamp free .x a) .y := by
  refine ⟨medModel 1 0, medModel 0 2, 1, ?_, ?_⟩
  · intro v
    cases v <;> simp [medModel_val_x, medModel_val_m, medModel_val_y, free]
  · simp [medModel_val_y, clamp, free]

/-! ## Two parallel mediators -/

/-- Nodes of the two-pathway family: driver `x`, parallel mediators `m₁`, `m₂`, outcome `y`. -/
inductive NetNode
  | x
  | m1
  | m2
  | y
  deriving DecidableEq, Repr

/-- Free values of the two-pathway family: both mediators follow `x`, and `y` is a
    weighted sum of the two mediators. -/
def netFree (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) : NetNode → ℝ
  | .x => (ρ .x).getD 0
  | .m1 => (ρ .m1).getD ((ρ .x).getD 0)
  | .m2 => (ρ .m2).getD ((ρ .x).getD 0)
  | .y => w₁ * (ρ .m1).getD ((ρ .x).getD 0) + w₂ * (ρ .m2).getD ((ρ .x).getD 0)

@[simp] theorem netFree_x (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    netFree w₁ w₂ ρ .x = (ρ .x).getD 0 := rfl

@[simp] theorem netFree_m1 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    netFree w₁ w₂ ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0) := rfl

@[simp] theorem netFree_m2 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    netFree w₁ w₂ ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0) := rfl

@[simp] theorem netFree_y (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    netFree w₁ w₂ ρ .y =
      w₁ * (ρ .m1).getD ((ρ .x).getD 0) + w₂ * (ρ .m2).getD ((ρ .x).getD 0) := rfl

theorem mkVal_netFree_x (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    mkVal (netFree w₁ w₂) ρ .x = (ρ .x).getD 0 := by
  unfold mkVal
  cases h : ρ .x <;> simp [h, netFree_x]

theorem mkVal_netFree_m1 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    mkVal (netFree w₁ w₂) ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0) := by
  unfold mkVal
  cases h : ρ .m1 <;> simp [h, netFree_m1]

theorem mkVal_netFree_m2 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    mkVal (netFree w₁ w₂) ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0) := by
  unfold mkVal
  cases h : ρ .m2 <;> simp [h, netFree_m2]

theorem netFree_inv (w₁ w₂ : ℝ) : ∀ (ρ : NodeIntervention NetNode) (n v : NetNode), v ≠ n →
    netFree w₁ w₂ (Function.update ρ n (some (mkVal (netFree w₁ w₂) ρ n))) v
      = netFree w₁ w₂ ρ v := by
  intro ρ n v hvn
  cases n <;> cases v
  · exact absurd rfl hvn
  · simp [netFree_m1, mkVal_netFree_x]
  · simp [netFree_m2, mkVal_netFree_x]
  · simp [netFree_y, mkVal_netFree_x]
  · simp [netFree_x]
  · exact absurd rfl hvn
  · simp [netFree_m2, mkVal_netFree_m1]
  · simp [netFree_y, mkVal_netFree_m1]
  · simp [netFree_x]
  · simp [netFree_m1, mkVal_netFree_m2]
  · exact absurd rfl hvn
  · simp [netFree_y, mkVal_netFree_m2]
  · simp [netFree_x]
  · simp [netFree_m1]
  · simp [netFree_m2]
  · exact absurd rfl hvn

/-- The two-pathway model with weights `w₁` and `w₂`. -/
def netModel (w₁ w₂ : ℝ) : CausalModel NetNode :=
  CausalModel.ofFree (netFree w₁ w₂) (netFree_inv w₁ w₂)

theorem netModel_val_x (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    (netModel w₁ w₂).val ρ .x = (ρ .x).getD 0 := mkVal_netFree_x w₁ w₂ ρ

theorem netModel_val_m1 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    (netModel w₁ w₂).val ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0) := mkVal_netFree_m1 w₁ w₂ ρ

theorem netModel_val_m2 (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    (netModel w₁ w₂).val ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0) := mkVal_netFree_m2 w₁ w₂ ρ

theorem netModel_val_y (w₁ w₂ : ℝ) (ρ : NodeIntervention NetNode) :
    (netModel w₁ w₂).val ρ .y =
      (ρ .y).getD (w₁ * (ρ .m1).getD ((ρ .x).getD 0) + w₂ * (ρ .m2).getD ((ρ .x).getD 0)) := by
  change mkVal (netFree w₁ w₂) ρ .y = _
  unfold mkVal
  cases h : ρ .y <;> simp [netFree_y]

/-- **Total effect of the two-pathway family**: the two pathway weights add. -/
theorem netModel_totalEffect (w₁ w₂ a b : ℝ) :
    (netModel w₁ w₂).totalEffect .x .y a b = (w₁ + w₂) * (b - a) := by
  unfold CausalModel.totalEffect
  rw [netModel_val_y, netModel_val_y]
  simp [clamp, free]
  ring

/-- **Redundant pathway intervention.**

Holding one of two parallel mediators fixed leaves exactly the other pathway's share of
the effect. Blocking one arm does not abolish the response when the other arm is intact;
it removes only its own contribution. -/
theorem redundant_pathway_intervention (w₁ w₂ a b : ℝ) :
    (netModel w₁ w₂).val (clamp (clamp free .x b) .m1 a) .y -
      (netModel w₁ w₂).val (clamp (clamp free .x a) .m1 a) .y = w₂ * (b - a) := by
  rw [netModel_val_y, netModel_val_y]
  simp [clamp, free]
  ring

/-- **Competing pathway net effect: the sign is not determined by the wiring.**

Two models with the same wiring — both mediators driven by `x`, both feeding `y` — have
total effects of opposite sign, because the weights of the two arms differ. Which arm
dominates is an empirical question, not a consequence of the graph. -/
theorem competing_pathway_sign_indeterminacy :
    ∃ (M₁ M₂ : CausalModel NetNode) (a b : ℝ),
      M₁.totalEffect .x .y a b > 0 ∧ M₂.totalEffect .x .y a b < 0 := by
  refine ⟨netModel 3 (-1), netModel 1 (-3), 0, 1, ?_, ?_⟩
  · rw [netModel_totalEffect]; norm_num
  · rw [netModel_totalEffect]; norm_num

/-! ## A nonlinear gate -/

/-- Nodes of the gate model: two inputs and an output that responds only when both are
    at the threshold. -/
inductive GateNode
  | m1
  | m2
  | y
  deriving DecidableEq, Repr

/-- Free values of the gate model: the output is `1` exactly when both inputs are `1`. -/
noncomputable def gateFree (ρ : NodeIntervention GateNode) : GateNode → ℝ
  | .m1 => (ρ .m1).getD 0
  | .m2 => (ρ .m2).getD 0
  | .y => if (ρ .m1).getD 0 = 1 ∧ (ρ .m2).getD 0 = 1 then 1 else 0

@[simp] theorem gateFree_m1 (ρ : NodeIntervention GateNode) :
    gateFree ρ .m1 = (ρ .m1).getD 0 := rfl

@[simp] theorem gateFree_m2 (ρ : NodeIntervention GateNode) :
    gateFree ρ .m2 = (ρ .m2).getD 0 := rfl

@[simp] theorem gateFree_y (ρ : NodeIntervention GateNode) :
    gateFree ρ .y = if (ρ .m1).getD 0 = 1 ∧ (ρ .m2).getD 0 = 1 then 1 else 0 := rfl

theorem mkVal_gateFree_m1 (ρ : NodeIntervention GateNode) :
    mkVal gateFree ρ .m1 = (ρ .m1).getD 0 := by
  unfold mkVal
  cases h : ρ .m1 <;> simp [h, gateFree_m1]

theorem mkVal_gateFree_m2 (ρ : NodeIntervention GateNode) :
    mkVal gateFree ρ .m2 = (ρ .m2).getD 0 := by
  unfold mkVal
  cases h : ρ .m2 <;> simp [h, gateFree_m2]

theorem gateFree_inv : ∀ (ρ : NodeIntervention GateNode) (n v : GateNode), v ≠ n →
    gateFree (Function.update ρ n (some (mkVal gateFree ρ n))) v = gateFree ρ v := by
  intro ρ n v hvn
  cases n <;> cases v
  · exact absurd rfl hvn
  · simp [gateFree_m2]
  · simp [gateFree_y, mkVal_gateFree_m1]
  · simp [gateFree_m1]
  · exact absurd rfl hvn
  · simp [gateFree_y, mkVal_gateFree_m2]
  · simp [gateFree_m1]
  · simp [gateFree_m2]
  · exact absurd rfl hvn

/-- The gate model: both inputs must be present for the output to switch on. -/
noncomputable def gateModel : CausalModel GateNode :=
  CausalModel.ofFree gateFree gateFree_inv

theorem gateModel_val_y (ρ : NodeIntervention GateNode) :
    gateModel.val ρ .y =
      (ρ .y).getD (if (ρ .m1).getD 0 = 1 ∧ (ρ .m2).getD 0 = 1 then 1 else 0) := by
  change mkVal gateFree ρ .y = _
  unfold mkVal
  cases h : ρ .y <;> simp [gateFree_y]

/-- **Counterexample to unrestricted causal composition.**

Neither input of the gate matters on its own, and together they switch the output on.
Single-node relevance does not compose: "intervention `i` is irrelevant" and
"intervention `j` is irrelevant" do not imply "`i` and `j` together are irrelevant".

This is why a claim such as "blocking either node alone is sufficient" cannot be derived
from two separate single-node experiments without an explicit interaction assumption. -/
theorem conditional_synthetic_dependency :
    ∃ (M : CausalModel GateNode),
      M.val (clamp free .m1 1) .y = M.val free .y ∧
      M.val (clamp free .m2 1) .y = M.val free .y ∧
      M.val (clamp (clamp free .m1 1) .m2 1) .y ≠ M.val free .y := by
  refine ⟨gateModel, ?_, ?_, ?_⟩
  · rw [gateModel_val_y, gateModel_val_y]
    simp [clamp, free]
  · rw [gateModel_val_y, gateModel_val_y]
    simp [clamp, free]
  · rw [gateModel_val_y, gateModel_val_y]
    simp [clamp, free]

end BioLib.Causality.Models
