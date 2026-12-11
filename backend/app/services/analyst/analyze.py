from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.services.analyst.llm_providers.base import LLMProvider
from app.services.analyst.prompts import build_prompt
from app.services.analyst.validator import EvidenceValidationError, validate_analyst_output


async def analyze(
    provider: LLMProvider,
    bundle_summary: str,
    evidence_ids: set[str],
    db: AsyncSession,
    incident_id: int,
    rag_context: str = "",
) -> dict[str, object]:
    prompt = build_prompt(bundle_summary, rag_context)
    for _ in range(3):
        raw = await provider.complete(prompt)
        try:
            output = validate_analyst_output(raw, evidence_ids)
            await write_audit(
                db, "analyst", "incident.analysed", incident_id, evidence_ids, "validated"
            )
            return output
        except EvidenceValidationError as exc:
            prompt = f"{prompt}\nVALIDATION_ERROR: {exc}"
    raise EvidenceValidationError("LLM output failed validation after 3 attempts")
