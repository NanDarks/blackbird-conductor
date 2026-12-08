"""پایهٔ BlackBird — قانون داده است، کد مجری.

ترتیب حقیقت:
    قانون (RuleBook) → هسته (Kernel) → تصمیم (Decision) → دفتر (Journal) → اجرا (Gateway)

هیچ ماژولی در این بسته عدد سیاستی ندارد. اعداد از قانون می‌آیند.
"""

from .angrybird import (
    FACT_ANGRY_CREATION,
    MODE_OBSERVER,
    AngryBirdUnit,
    CreationDecision,
    CreationRequest,
    evaluate_creation,
)
from .angrybird_checks import AngryBirdGateCheck
from .contracts import (
    Action,
    CheckResult,
    Decision,
    DecisionContext,
    MarketSnapshot,
    Phase,
    Proposal,
    ReasonCode,
    Severity,
    Side,
    Verdict,
    Vote,
    canonical_json,
    sha256_hex,
)
from .council import QUORUM_RULE_ID, Council, CouncilCheck
from .economy import (
    FACT_ECONOMY,
    FACT_MODEL_REQUESTS,
    EconomyState,
    ModelRequest,
    Service,
)
from .economy_checks import CostPolicyCheck, ModelPolicyCheck
from .errors import (
    BlackBirdError,
    ConstitutionError,
    ExecutionRefused,
    MissingParam,
    MissingRule,
)
from .execution import Broker, GuardedGateway, Order
from .journal import HashChainJournal, Record
from .kernel import Check, Kernel
from .life import (
    FACT_CORE_REPORTS,
    FACT_LIFE,
    FACT_TOPOLOGY,
    CoreReport,
    CoreSpec,
    Dolphin,
    HealthReport,
    LifeState,
    Supervisor,
    SupervisorReport,
    Tier,
    Topology,
    Vitals,
    PEER_COUNT,
)
from .life_checks import DolphinAuthorityCheck, IsolationCheck, TopologyCheck
from .pipeline import CycleResult, Pipeline
from .rulebook import Param, Principle, Rule, RuleBook

__all__ = [
    "Action",
    "AngryBirdGateCheck",
    "AngryBirdUnit",
    "CreationDecision",
    "CreationRequest",
    "FACT_ANGRY_CREATION",
    "MODE_OBSERVER",
    "evaluate_creation",
    "BlackBirdError",
    "Broker",
    "Check",
    "CheckResult",
    "CoreReport",
    "CoreSpec",
    "CostPolicyCheck",
    "Dolphin",
    "DolphinAuthorityCheck",
    "EconomyState",
    "FACT_CORE_REPORTS",
    "FACT_ECONOMY",
    "FACT_LIFE",
    "FACT_MODEL_REQUESTS",
    "FACT_TOPOLOGY",
    "HealthReport",
    "IsolationCheck",
    "LifeState",
    "ModelPolicyCheck",
    "ModelRequest",
    "PEER_COUNT",
    "Service",
    "Supervisor",
    "SupervisorReport",
    "Tier",
    "Topology",
    "Vitals",
    "TopologyCheck",
    "ConstitutionError",
    "Council",
    "CouncilCheck",
    "CycleResult",
    "Decision",
    "DecisionContext",
    "ExecutionRefused",
    "GuardedGateway",
    "HashChainJournal",
    "Kernel",
    "MarketSnapshot",
    "MissingParam",
    "MissingRule",
    "Order",
    "Param",
    "Phase",
    "Pipeline",
    "Principle",
    "Proposal",
    "QUORUM_RULE_ID",
    "ReasonCode",
    "Record",
    "Rule",
    "RuleBook",
    "Severity",
    "Side",
    "Verdict",
    "Vote",
    "canonical_json",
    "sha256_hex",
]
