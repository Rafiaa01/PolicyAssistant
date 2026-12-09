from datetime import date

import pytest

import src.policies.metadata_services as metadata_service
from src.policies.metadata_services import load_metadata, register_policies
from src.policies.schemas import (
    PolicyAmendment,
    PolicyApplicability,
    PolicyDocument,
)


def create_policy(
    document_id="HR-AL",
    version="v1",
    effective_from="2023-01-01",
    supersedes=None,
):
    return PolicyDocument(
        document_id=document_id,
        policy_family="annual_leave",
        document_type="policy",
        version=version,
        effective_from=date.fromisoformat(effective_from),
        supersedes=supersedes,
        applies_to=PolicyApplicability(
            offices=["Karachi", "Lahore", "Dubai"],
            employment_types=["full_time", "contract"],
        ),
        sections=["1", "2", "2.1", "2.2", "5", "5.1"],
        file_path=f"documents/{document_id}_{version}.pdf",
    )


def create_addendum():
    return PolicyDocument(
        document_id="HR-AL-KHI",
        policy_family="annual_leave",
        document_type="office_addendum",
        version="v1",
        effective_from=date(2026, 1, 1),
        applies_to=PolicyApplicability(
            offices=["Karachi"],
            employment_types=["full_time", "contract"],
        ),
        sections=["2", "5"],
        file_path="documents/HR-AL-KHI_v1.pdf",
        amends=PolicyAmendment(
            document_id="HR-AL",
            version="v2",
            sections_replaced=["2.1", "5.1"],
        ),
    )


@pytest.fixture
def temporary_metadata(tmp_path, monkeypatch):
    metadata_file = tmp_path / "policies.json"
    monkeypatch.setattr(
        metadata_service,
        "METADATA_FILE",
        metadata_file,
    )
    return metadata_file


def test_register_multiple_policies(temporary_metadata):
    policies = [
        create_policy(),
        create_policy(
            version="v2",
            effective_from="2025-01-01",
            supersedes="HR-AL v1",
        ),
        create_addendum(),
    ]

    register_policies(policies)
    metadata = load_metadata()

    assert len(metadata.documents) == 3

    first_version = next(
        doc
        for doc in metadata.documents
        if doc.document_id == "HR-AL" and doc.version == "v1"
    )

    assert first_version.effective_to == date(2025, 1, 1)


def test_batch_rejects_duplicate_document(temporary_metadata):
    with pytest.raises(ValueError, match="already registered"):
        register_policies(
            [
                create_policy(),
                create_policy(),
            ]
        )

    assert load_metadata().documents == []


def test_batch_rejects_invalid_addendum(temporary_metadata):
    with pytest.raises(ValueError, match="referenced by the addendum"):
        register_policies(
            [
                create_policy(),
                create_addendum(),
            ]
        )

    assert load_metadata().documents == []


def test_batch_rejects_nonexistent_replacement_section(temporary_metadata):
    invalid_addendum = create_addendum()
    invalid_addendum.amends.sections_replaced = ["9.1"]

    with pytest.raises(ValueError):
        register_policies(
            [
                create_policy(
                    version="v2",
                    effective_from="2025-01-01",
                    supersedes="HR-AL v1",
                ),
                invalid_addendum,
            ]
        )

    assert load_metadata().documents == []


def test_failed_batch_does_not_modify_existing_metadata(
    temporary_metadata,
):
    register_policies([create_policy()])
    before = load_metadata()

    invalid_addendum = create_addendum()
    invalid_addendum.amends.sections_replaced = ["9.1"]

    with pytest.raises(ValueError):
        register_policies(
            [
                create_policy(
                    version="v2",
                    effective_from="2025-01-01",
                    supersedes="HR-AL v1",
                ),
                invalid_addendum,
            ]
        )

    after = load_metadata()

    assert after == before
    assert len(after.documents) == 1
    assert after.documents[0].effective_to is None


def test_reject_empty_batch(temporary_metadata):
    with pytest.raises(ValueError, match="No policy documents provided"):
        register_policies([])

    assert load_metadata().documents == []


def test_batch_rejects_nonexistent_subsection(temporary_metadata):
    invalid_addendum = create_addendum()
    invalid_addendum.amends.sections_replaced = ["2.9"]

    with pytest.raises(ValueError, match="Section 2.9 does not exist"):
        register_policies([
            create_policy(
                version="v1",
            ),
            create_policy(
                version="v2",
                effective_from="2025-01-01",
                supersedes="HR-AL v1",
            ),
            invalid_addendum,
        ])

    assert load_metadata().documents == []
