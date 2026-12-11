"""Write, transport and session faults through the two application pumps."""

from test_machine_protocol import Script, read_reply, records, request


READ = request(1, 3, 0x0101, 1)
SETTING = request(1, 3, 0x0206, 1)
WRITE = request(1, 6, 0x0206, 750)
CONFIRM = "config set threshold 750 confirm"


def seed(executable, sku):
    s = Script(executable, True, sku)
    sample = s.command("read realtime")
    sampled = s.reply(read_reply(1, 751))
    s.command("config read threshold")
    s.reply(read_reply(1, 100))
    settings = s.command("settings")
    s.command("maintenance on isolated")
    return s, sample, sampled, settings


def threshold(s, step):
    return next(x for x in s.answer(step)["data"]["settings"] if x["key"] == "threshold")


def write_fault(profile, sku, fault, emit):
    s, sample, sampled, before = seed(profile.executable, sku)
    if fault == "cancel-drain":
        s.step("hold-drain")
    if fault == "backpressure":
        s.step("limit 0")
    start = s.command(CONFIRM)
    ack = fault in ("verification-expiry", "mismatch", "backpressure")
    if fault == "admission-expiry":
        s.steps[start - 1] = "^" + s.steps[start - 1][1:]
    if ack:
        ack_step = s.reply(WRITE)
    pending = None
    if fault == "cancel-drain":
        s.step("expect-de 1")
        cancel = s.command("stop 3")
        s.step("expect-de 1")
        end = s.step("release-drain")
        s.step("expect-de 0")
    elif fault == "backpressure":
        s.reply(read_reply(1, 750))
        end = s.step("limit 17")
    elif fault == "mismatch":
        end = s.reply(read_reply(1, 700))
    else:
        # At 115200 8N1 the FC06 + FC03 budget is 108393 us (reported ceiling 109 ms).
        remaining = 108393 - (profile.delay_ms * 1000 if ack else 0)
        if fault != "admission-expiry":
            pending = s.step(f"tick {remaining - 1}")
            remaining = 1
        end = s.step(f"tick {remaining}")
    if fault in ("lost-ack", "cancel-drain", "verification-expiry"):
        # A qualified late reply inside the late-reply guard settles the retired exchange
        # attributably, so the next request needs no attribution marker.
        s.reply(read_reply(1, 750) if ack else WRITE)
    s.step("tick 2000000")
    after = s.command("settings")
    cached = s.command("latest realtime")
    retry = s.command("read realtime")
    resumed = s.reply(read_reply(1, 752))
    s.run()

    frames = [] if fault == "admission-expiry" else [WRITE]
    if ack:
        frames.append(SETTING)
        assert s.tx_at[ack_step] == [(115200, SETTING)]
    assert s.tx == [(115200, f) for f in [READ, SETTING, *frames, READ]]
    assert s.tx_at[start] == ([(115200, WRITE)] if frames else [])
    output = records(b"".join(s.output[start:end + 1]))
    admitted, done = [r for r in output if r["req"] == s.ids[start]]
    assert (admitted["phase"], done["phase"]) == ("accepted", "done")
    assert all(admitted[k] == done[k] for k in ("boot", "session", "req", "cmd", "op"))
    assert admitted["data"]["timeoutMs"] == 109
    if pending is not None:
        assert not records(s.output[pending])
    if fault == "backpressure":
        assert not any(s.output[start:end])
    if fault == "cancel-drain":
        control, = [r for r in output if r["req"] == s.ids[cancel]]
        assert control["code"] == "OK" and control["data"]["targetOp"] == admitted["op"]
    prior = threshold(s, before)
    history = threshold(s, after)
    assert prior["trusted"] and prior["raw"] == 100
    first = s.answer(sample, sampled)["data"]["sample"]
    last = s.answer(cached)["data"]["sample"]
    for key in ("model", "address", "bindingGeneration", "raw", "sampleGeneration", "observationMs"):
        assert first[key] == last[key], key
    assert last["raw"] == 751 and s.answer(retry, resumed)["data"]["sample"]["raw"] == 752

    code, disposition, raw = {
        "admission-expiry": ("TIMEOUT", "Timeout", 100),
        "verification-expiry": ("TIMEOUT", "Timeout", 100),
        "lost-ack": ("TIMEOUT", "Timeout", 100),
        "cancel-drain": ("ABORTED", "Cancelled", 100),
        "mismatch": ("CONFIG_MISMATCH", "Failed", 700),
        "backpressure": ("OK", "Ok", 750),
    }[fault]
    if raw == 100:
        assert history["observationMs"] == prior["observationMs"]
    d = done["data"]
    if code == "TIMEOUT":
        assert d["elapsedMs"] == 108
    expected = dict(code=code, detail=700 if fault == "mismatch" else 0, disposition=disposition,
                    transfers=len(frames), acknowledged=ack, verified=fault == "backpressure",
                    observed=raw if raw != 100 else None, raw=raw,
                    effectUncertain=raw == 100 and bool(frames), trusted=raw != 100 or not frames)
    actual = {k: d[k] for k in ("disposition", "transfers", "acknowledged", "verified",
                                "observed", "effectUncertain")}
    actual.update(code=done["code"], detail=done["detail"], raw=history["raw"], trusted=history["trusted"])
    emit(fault, s, start, end, 0x0206, expected, actual)


def session_fault(profile, sku, reboot, emit):
    # Capture a real success for the same boot, command, request and generation, under a different nonce.
    old, *_ = seed(profile.executable, sku)
    old.steps[0] = ">@1 session previous"
    old.command(CONFIRM)
    old.reply(WRITE)
    verified = old.reply(read_reply(1, 750))
    old.run()
    stale = old.output[verified]
    former, = records(stale)
    assert former["data"]["verified"] and former["data"]["observed"] == 750

    current, *_ = seed(profile.executable, sku)
    start = current.command(CONFIRM)
    query = current.command("job status")
    current.run()
    admission, = records(current.output[start])
    assert former["session"] != admission["session"]
    assert all(former[k] == admission[k] for k in ("boot", "cmd", "req", "op"))
    assert current.tx == [(115200, f) for f in (READ, SETTING, WRITE)]

    # Route a delayed console record without sending any additional sensor command.
    current.output[start] += stale
    current.injections = {"staleSource": old.steps, "terminal": former}
    if reboot:
        fresh = Script([*profile.executable, "--new-boot"], False)
        fresh.step(current.steps[query - 1])
        fresh.step(">@1 session recovered")
        fresh.step(">@2 job status")
        fresh.run()
        reset, = records(fresh.output[1])
        assert reset["boot"] != admission["boot"] and reset["session"] is None
        assert reset["code"] == "DISALLOWED" and not fresh.tx
        current.injections["restartBefore"] = current.steps[query - 1]
        current.injections["rebootBackend"] = fresh.executable
        # A buffered terminal from the interrupted session would match every key
        # unless observing the reboot invalidated its outstanding request.
        completed, *_ = seed(profile.executable, sku)
        completed.command(CONFIRM)
        completed.reply(WRITE)
        completed_end = completed.reply(read_reply(1, 750))
        completed.run()
        late = completed.output[completed_end]
        matched, = records(late)
        assert all(matched[k] == admission[k] for k in ("boot", "session", "req", "cmd", "op"))
        current.injections["interruptedSessionTerminal"] = matched
        current.output[query] = fresh.output[1] + stale + late
        current.steps.extend(fresh.steps[1:])
        current.output.extend(fresh.output[2:])
        current.tx_at.extend(fresh.tx_at[2:])
    else:
        active = current.answer(query)["data"]
        assert active["active"] and active["op"] == admission["op"]
    # The report replays every command and chunk through Console and checks the write's unknown outcome.
    emit("reboot-after-write" if reboot else "stale-terminal", current, start, len(current.steps),
         0x0206, {"outcome": "unknown", "confirmations": 1,
                  "error": "boot changed, attach a fresh session" if reboot
                  else "deadline expired without a correlated terminal"},
         {"confirmations": sum(step.endswith(" confirm") for step in current.steps)})


def run_faults(profile, sku, emit):
    for name in ("admission-expiry", "verification-expiry", "lost-ack", "mismatch",
                 "cancel-drain", "backpressure"):
        write_fault(profile, sku, name, emit)
    for reboot in (False, True):
        session_fault(profile, sku, reboot, emit)
    s = Script(profile.executable, True, sku)
    s.step("baud-error -311")
    failure = s.command("host baud 9600")
    s.step("baud-error 0")
    read = s.command("read realtime")
    recovered = s.reply(read_reply(1, 751))
    s.run()
    assert not s.tx_at[failure] and s.tx == [(115200, READ)]
    assert s.answer(read, recovered)["data"]["sample"]["raw"] == 751
    done, = records(s.output[failure])
    emit("rejected-host-baud", s, failure, failure, None, {"code": "IO", "detail": -311},
         {"code": done["code"], "detail": done["detail"]})
