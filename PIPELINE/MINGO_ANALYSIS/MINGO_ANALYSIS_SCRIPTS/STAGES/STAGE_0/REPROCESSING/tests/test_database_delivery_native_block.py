"""A known native shape failure is quarantined with verifiable source bytes."""
import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import database_delivery as delivery
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as guide


def test_native_shape_failure_requires_exact_decoder_context():
    lines=["error: =: nonconformant arguments (op1 is 36222x1, op2 is 36224x1)",
           "error: called from", "    unpackTRB3 at line 246 column 28"]
    assert delivery.native_decode_block_reason(lines)=="native_trb_index_length_mismatch"
    assert delivery.native_decode_block_reason(lines[:-1]) is None
    assert delivery.native_decode_block_reason(lines+[lines[0]]) is None
    assert delivery.native_decode_block_reason(lines+["error: unrelated"]) is None


def test_native_no_events_requires_exact_decoder_context():
    lines=["error: HLD staged unpack failed: No events", "error: called from",
           "    unpackerTRB3LunchContinuous at line 94 column 13",
           "    unpackingContinuous at line 125 column 36"]
    assert delivery.native_decode_block_reason(lines)=="native_no_events"
    assert delivery.native_decode_block_reason(lines[:-1]) is None
    assert delivery.native_decode_block_reason(lines+["error: unrelated"]) is None


def test_blocked_receipt_preserves_source_and_rejects_changed_evidence(tmp_path,monkeypatch):
    name="mi0224366000439"
    root=guide.prepare_root(tmp_path/"station","2",True)
    attempt=tmp_path/name;attempt.mkdir()
    source=attempt/f"{name}.hld.tar.gz";source.write_bytes(b"preserved archive")
    retained=attempt/"retained";retained.mkdir()
    (retained/f"{name}.hld").write_bytes(b"preserved hld")
    log=attempt/f"native-hld-s2-{name}.log"
    log.write_text("error: =: nonconformant arguments (op1 is 36222x1, op2 is 36224x1)\n"
                   "error: called from\n    unpackTRB3 at line 246 column 28\n")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    receipt=delivery.blocked_native_receipt(attempt,"2",name,source,digest)
    monkeypatch.setattr(delivery,"g",guide,raising=False)
    delivery.validate_blocked_native(attempt,receipt,root,"2")
    source.write_bytes(b"changed archive")
    with pytest.raises(RuntimeError,match="Native decode evidence changed"):
        delivery.validate_blocked_native(attempt,receipt,root,"2")


def test_no_events_receipt_preserves_exact_source(tmp_path,monkeypatch):
    name="mi0225330120144"
    root=guide.prepare_root(tmp_path/"station","2",True)
    attempt=tmp_path/name;attempt.mkdir()
    source=attempt/f"{name}.hld.tar.gz";source.write_bytes(b"preserved archive")
    retained=attempt/"retained";retained.mkdir()
    (retained/f"{name}.hld").write_bytes(b"preserved hld")
    log=attempt/f"native-hld-s2-{name}.log"
    log.write_text("error: HLD staged unpack failed: No events\nerror: called from\n"
                   "    unpackerTRB3LunchContinuous at line 94 column 13\n"
                   "    unpackingContinuous at line 125 column 36\n")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    receipt=delivery.blocked_native_receipt(attempt,"2",name,source,digest)
    assert receipt["reason"]=="native_no_events"
    monkeypatch.setattr(delivery,"g",guide,raising=False)
    delivery.validate_blocked_native(attempt,receipt,root,"2")
