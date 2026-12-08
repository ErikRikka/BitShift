from __future__ import annotations

import os
import struct
from dataclasses import dataclass
from pathlib import Path

_IO_CHUNK = 8 * 1024 * 1024
_CONTAINER_BOXES = frozenset({b"moov", b"trak", b"mdia", b"minf", b"stbl"})
_VISUAL_SAMPLE_ENTRY_HEADER = 78  # bytes after the 8-byte box header
_UINT32_MAX = 0xFFFFFFFF


@dataclass
class QtVideoAtoms:
    logs: bytes | None = None
    colr: bytes | None = None
    trak_meta: bytes | None = None


def _pack_box(typ: bytes, body: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(body), typ) + body


def _iter_boxes(buf: bytes, start: int = 0, end: int | None = None):
    if end is None:
        end = len(buf)
    pos = start
    while pos + 8 <= end:
        sz, typ = struct.unpack(">I4s", buf[pos:pos + 8])
        hdr = 8
        if sz == 1:
            if pos + 16 > end:
                break
            sz = struct.unpack(">Q", buf[pos + 8:pos + 16])[0]
            hdr = 16
        elif sz == 0:
            sz = end - pos
        if sz < hdr or pos + sz > end:
            break
        yield typ, pos, pos + hdr, pos + sz
        pos += sz


def _scan_top_atoms(path: Path) -> list[tuple[bytes, int, int, int]]:
    atoms: list[tuple[bytes, int, int, int]] = []
    with path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        file_size = f.tell()
        pos = 0
        while pos + 8 <= file_size:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            sz, typ = struct.unpack(">I4s", hdr)
            hdr_len = 8
            if sz == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    break
                sz = struct.unpack(">Q", ext)[0]
                hdr_len = 16
            elif sz == 0:
                sz = file_size - pos
            if sz < hdr_len or pos + sz > file_size:
                break
            atoms.append((typ, pos, pos + hdr_len, pos + sz))
            pos += sz
    return atoms


def _is_video_trak(trak_body: bytes) -> bool:
    for typ, _s, cs, e in _iter_boxes(trak_body):
        if typ == b"mdia":
            for m_typ, _ms, mcs, me in _iter_boxes(trak_body, cs, e):
                if m_typ == b"hdlr":
                    hdlr_body = trak_body[mcs:me]
                    return len(hdlr_body) >= 12 and hdlr_body[8:12] == b"vide"
    return False


def _find_stsd_in_trak(trak_body: bytes) -> bytes | None:
    for typ, _s, cs, e in _iter_boxes(trak_body):
        if typ == b"mdia":
            for t2, _s2, cs2, e2 in _iter_boxes(trak_body, cs, e):
                if t2 == b"minf":
                    for t3, _s3, cs3, e3 in _iter_boxes(trak_body, cs2, e2):
                        if t3 == b"stbl":
                            for t4, _s4, cs4, e4 in _iter_boxes(trak_body, cs3, e3):
                                if t4 == b"stsd":
                                    return trak_body[cs4:e4]
    return None


def _iter_sample_entry_extensions(entry_body: bytes) -> tuple[list[tuple[bytes, int, int]], int]:
    """Iterate boxes inside VisualSampleEntry after the 78-byte fixed header.

    Returns ([(typ, start, end), ...], insert_pos) where insert_pos stops before
    any trailing 4-byte zero QuickTime terminator.
    """
    pos = _VISUAL_SAMPLE_ENTRY_HEADER
    end = len(entry_body)
    found: list[tuple[bytes, int, int]] = []
    while pos + 4 <= end:
        if entry_body[pos:pos + 4] == b"\x00\x00\x00\x00":
            break
        if pos + 8 > end:
            break
        sz, typ = struct.unpack(">I4s", entry_body[pos:pos + 8])
        if sz < 8 or pos + sz > end:
            break
        found.append((typ, pos, pos + sz))
        pos += sz
    return found, pos


def extract_qt_atoms(src: Path) -> QtVideoAtoms:
    try:
        top = _scan_top_atoms(src)
    except OSError:
        return QtVideoAtoms()

    moov_span = next((a for a in top if a[0] == b"moov"), None)
    if moov_span is None:
        return QtVideoAtoms()

    _typ, _s, cs, e = moov_span
    try:
        with src.open("rb") as f:
            f.seek(cs)
            moov_body = f.read(e - cs)
    except OSError:
        return QtVideoAtoms()

    atoms = QtVideoAtoms()
    for typ, _ts, tcs, te in _iter_boxes(moov_body):
        if typ != b"trak":
            continue
        trak_body = moov_body[tcs:te]
        if not _is_video_trak(trak_body):
            continue

        for child_typ, cs_s, _cs_c, cs_e in _iter_boxes(trak_body):
            if child_typ == b"meta" and atoms.trak_meta is None:
                atoms.trak_meta = trak_body[cs_s:cs_e]

        stsd_body = _find_stsd_in_trak(trak_body)
        if stsd_body and len(stsd_body) >= 16:
            entry_hdr = stsd_body[8:16]
            esz, _etyp = struct.unpack(">I4s", entry_hdr)
            if 8 + _VISUAL_SAMPLE_ENTRY_HEADER <= esz <= len(stsd_body) - 8:
                entry_body = stsd_body[16:8 + esz]
                exts, _ = _iter_sample_entry_extensions(entry_body)
                for ext_typ, ext_s, ext_e in exts:
                    if ext_typ == b"logs" and atoms.logs is None:
                        atoms.logs = entry_body[ext_s:ext_e]
                    elif ext_typ == b"colr" and atoms.colr is None:
                        atoms.colr = entry_body[ext_s:ext_e]
        break

    return atoms


def _convert_colr(colr_box: bytes, *, is_mp4: bool) -> bytes:
    if len(colr_box) < 12:
        return colr_box
    kind = colr_box[8:12]
    if is_mp4 and kind == b"nclc" and len(colr_box) == 18:
        prim, trc, mat = struct.unpack(">HHH", colr_box[12:18])
        return struct.pack(">I4s4sHHHB", 19, b"colr", b"nclx", prim, trc, mat, 0)
    if not is_mp4 and kind == b"nclx" and len(colr_box) >= 18:
        prim, trc, mat = struct.unpack(">HHH", colr_box[12:18])
        return struct.pack(">I4s4sHHH", 18, b"colr", b"nclc", prim, trc, mat)
    return colr_box


def _patch_stsd(stsd_body: bytes, atoms: QtVideoAtoms, *, is_mp4: bool) -> bytes:
    if len(stsd_body) < 16:
        return stsd_body
    prefix = stsd_body[:8]
    entry = stsd_body[8:]
    esz, etyp = struct.unpack(">I4s", entry[:8])
    if esz < 8 + _VISUAL_SAMPLE_ENTRY_HEADER or esz > len(entry):
        return stsd_body

    entry_body = entry[8:esz]
    exts, insert_pos = _iter_sample_entry_extensions(entry_body)
    existing_types = {t for t, _, _ in exts}

    additions = bytearray()
    if atoms.colr is not None and b"colr" not in existing_types:
        additions += _convert_colr(atoms.colr, is_mp4=is_mp4)
    if atoms.logs is not None and b"logs" not in existing_types:
        additions += atoms.logs

    if not additions:
        return stsd_body

    new_entry_body = entry_body[:insert_pos] + bytes(additions) + entry_body[insert_pos:]
    return prefix + _pack_box(etyp, new_entry_body) + entry[esz:]


def _patch_stbl_chain(container_body: bytes, atoms: QtVideoAtoms, *, is_mp4: bool) -> bytes:
    out = bytearray()
    for typ, s, cs, e in _iter_boxes(container_body):
        if typ in (b"mdia", b"minf", b"stbl"):
            patched = _patch_stbl_chain(container_body[cs:e], atoms, is_mp4=is_mp4)
            out += _pack_box(typ, patched)
        elif typ == b"stsd":
            patched = _patch_stsd(container_body[cs:e], atoms, is_mp4=is_mp4)
            out += _pack_box(b"stsd", patched)
        else:
            out += container_body[s:e]
    return bytes(out)


def _strip_duplicate_creation_time(meta_body: bytes) -> bytes | None:
    """Remove redundant mdta 'creation_time' key from moov/meta while preserving everything else.

    Returns the modified meta body, the original meta_body if unchanged, or None if meta became empty.
    """
    if len(meta_body) >= 8 and meta_body[4:8] == b"hdlr":
        vf_prefix = b""
        boxes_start = 0
    elif len(meta_body) >= 12 and meta_body[8:12] == b"hdlr":
        vf_prefix = meta_body[:4]
        boxes_start = 4
    else:
        return meta_body

    children = list(_iter_boxes(meta_body, boxes_start))
    hdlr_span = next((c for c in children if c[0] == b"hdlr"), None)
    keys_span = next((c for c in children if c[0] == b"keys"), None)
    ilst_span = next((c for c in children if c[0] == b"ilst"), None)
    if hdlr_span is None or keys_span is None or ilst_span is None:
        return meta_body

    hdlr_body = meta_body[hdlr_span[2]:hdlr_span[3]]
    if len(hdlr_body) < 12 or hdlr_body[8:12] != b"mdta":
        return meta_body

    keys_body = meta_body[keys_span[2]:keys_span[3]]
    if len(keys_body) < 8:
        return meta_body
    keys_vf = keys_body[:4]
    entry_count = struct.unpack(">I", keys_body[4:8])[0]

    pos = 8
    kept_entries: list[bytes] = []
    idx_map: dict[int, int] = {}
    removed_any = False

    for old_idx in range(1, entry_count + 1):
        if pos + 8 > len(keys_body):
            return meta_body
        k_sz, k_ns = struct.unpack(">I4s", keys_body[pos:pos + 8])
        if k_sz < 8 or pos + k_sz > len(keys_body):
            return meta_body
        k_val = keys_body[pos + 8:pos + k_sz]
        if k_ns == b"mdta" and k_val == b"creation_time":
            removed_any = True
        else:
            new_idx = len(kept_entries) + 1
            idx_map[old_idx] = new_idx
            kept_entries.append(keys_body[pos:pos + k_sz])
        pos += k_sz

    if not removed_any:
        return meta_body
    if not kept_entries:
        return None

    new_keys_body = keys_vf + struct.pack(">I", len(kept_entries)) + b"".join(kept_entries)
    ilst_body = meta_body[ilst_span[2]:ilst_span[3]]
    new_ilst_items = bytearray()
    ipos = 0
    while ipos + 8 <= len(ilst_body):
        isz, ikey = struct.unpack(">II", ilst_body[ipos:ipos + 8])
        if isz < 8 or ipos + isz > len(ilst_body):
            return meta_body
        if ikey in idx_map:
            new_ilst_items += struct.pack(">II", isz, idx_map[ikey]) + ilst_body[ipos + 8:ipos + isz]
        ipos += isz

    out = bytearray(vf_prefix)
    for typ, s, _cs, e in children:
        if typ == b"keys":
            out += _pack_box(b"keys", new_keys_body)
        elif typ == b"ilst":
            out += _pack_box(b"ilst", bytes(new_ilst_items))
        else:
            out += meta_body[s:e]
    return bytes(out)


def _patch_moov_body(moov_body: bytes, atoms: QtVideoAtoms, *, is_mp4: bool) -> bytes:
    out = bytearray()
    video_patched = False

    for typ, s, cs, e in _iter_boxes(moov_body):
        if typ == b"trak" and not video_patched and _is_video_trak(moov_body[cs:e]):
            video_patched = True
            trak_body = moov_body[cs:e]
            new_trak = bytearray()
            has_trak_meta = False

            for t_typ, ts, tcs, te in _iter_boxes(trak_body):
                if t_typ == b"mdia":
                    patched_mdia = _patch_stbl_chain(trak_body[tcs:te], atoms, is_mp4=is_mp4)
                    new_trak += _pack_box(b"mdia", patched_mdia)
                elif t_typ == b"meta":
                    has_trak_meta = True
                    new_trak += trak_body[ts:te]
                else:
                    new_trak += trak_body[ts:te]

            if not is_mp4 and atoms.trak_meta is not None and not has_trak_meta:
                new_trak += atoms.trak_meta

            out += _pack_box(b"trak", bytes(new_trak))
        elif typ == b"meta":
            cleaned = _strip_duplicate_creation_time(moov_body[cs:e])
            if cleaned is not None:
                out += _pack_box(b"meta", cleaned)
        elif typ == b"udta":
            udta_out = bytearray()
            for utyp, us, ucs, ue in _iter_boxes(moov_body, cs, e):
                if utyp == b"meta":
                    cleaned = _strip_duplicate_creation_time(moov_body[ucs:ue])
                    if cleaned is not None:
                        udta_out += _pack_box(b"meta", cleaned)
                else:
                    udta_out += moov_body[us:ue]
            if udta_out:
                out += _pack_box(b"udta", bytes(udta_out))
        else:
            out += moov_body[s:e]

    return bytes(out)


def _shift_offsets_recursive(container_body: bytes, delta: int) -> tuple[bytes, bool]:
    out = bytearray()
    changed = False
    for typ, s, cs, e in _iter_boxes(container_body):
        if typ in _CONTAINER_BOXES:
            sub, sub_changed = _shift_offsets_recursive(container_body[cs:e], delta)
            if sub_changed:
                changed = True
                out += _pack_box(typ, sub)
            else:
                out += container_body[s:e]
        elif typ == b"stco" and e - cs >= 8:
            body = container_body[cs:e]
            cnt = struct.unpack(">I", body[4:8])[0]
            if 8 + cnt * 4 > len(body):
                out += container_body[s:e]
                continue
            vals = [struct.unpack(">I", body[8 + i * 4:12 + i * 4])[0] + delta for i in range(cnt)]
            if any(v < 0 for v in vals):
                raise ValueError("negative chunk offset after moov resize")
            if any(v > _UINT32_MAX for v in vals):
                co64_body = body[:8] + b"".join(struct.pack(">Q", v) for v in vals)
                out += _pack_box(b"co64", co64_body)
            else:
                stco_body = body[:8] + b"".join(struct.pack(">I", v) for v in vals)
                out += _pack_box(b"stco", stco_body)
            changed = True
        elif typ == b"co64" and e - cs >= 8:
            body = container_body[cs:e]
            cnt = struct.unpack(">I", body[4:8])[0]
            if 8 + cnt * 8 > len(body):
                out += container_body[s:e]
                continue
            vals = [struct.unpack(">Q", body[8 + i * 8:16 + i * 8])[0] + delta for i in range(cnt)]
            co64_body = body[:8] + b"".join(struct.pack(">Q", v) for v in vals)
            out += _pack_box(b"co64", co64_body)
            changed = True
        else:
            out += container_body[s:e]
    return bytes(out), changed


def _shift_chunk_offsets_fixed_point(moov_body: bytes, initial_delta: int) -> bytes:
    """Shift chunk offsets, converging cleanly even if an stco box upgrades to co64."""
    current_body = moov_body
    delta = initial_delta
    for _ in range(4):
        shifted_body, _ = _shift_offsets_recursive(moov_body, delta)
        new_delta = initial_delta + (len(shifted_body) - len(moov_body))
        current_body = shifted_body
        if new_delta == delta:
            break
        delta = new_delta
    return current_body


def _copy_range(fin, fout, length: int) -> None:
    remaining = length
    while remaining > 0:
        chunk = fin.read(min(_IO_CHUNK, remaining))
        if not chunk:
            break
        fout.write(chunk)
        remaining -= len(chunk)


def carry_qt_atoms(src: Path, dst: Path) -> bool:
    """Copy Apple Log (`logs`), `colr`, and track-level QuickTime metadata from src to dst,
    and deduplicate FFmpeg's double `creation_time` mdta entry.
    """
    atoms = extract_qt_atoms(src)
    try:
        top = _scan_top_atoms(dst)
    except OSError:
        return False

    moov_idx = next((i for i, a in enumerate(top) if a[0] == b"moov"), None)
    if moov_idx is None:
        return False

    _typ, moov_s, moov_cs, moov_e = top[moov_idx]
    mdat_idx = next((i for i, a in enumerate(top) if a[0] == b"mdat"), None)
    is_mp4 = dst.suffix.lower() != ".mov"

    try:
        with dst.open("rb") as f:
            f.seek(moov_cs)
            old_moov_body = f.read(moov_e - moov_cs)
    except OSError:
        return False

    new_moov_body = _patch_moov_body(old_moov_body, atoms, is_mp4=is_mp4)
    if new_moov_body == old_moov_body:
        return False

    new_moov = _pack_box(b"moov", new_moov_body)
    delta = len(new_moov) - (moov_e - moov_s)
    if mdat_idx is not None and moov_idx < mdat_idx and delta != 0:
        shifted_body = _shift_chunk_offsets_fixed_point(new_moov_body, delta)
        new_moov = _pack_box(b"moov", shifted_body)

    tmp = dst.with_name(dst.name + ".qtmeta_tmp")
    try:
        with dst.open("rb") as fin, tmp.open("wb") as fout:
            _copy_range(fin, fout, moov_s)
            fout.write(new_moov)
            fin.seek(moov_e)
            while True:
                chunk = fin.read(_IO_CHUNK)
                if not chunk:
                    break
                fout.write(chunk)
        os.replace(tmp, dst)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise

    return True
