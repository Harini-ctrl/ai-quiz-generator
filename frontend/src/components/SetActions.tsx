import { useState } from "react";
import { api, ApiError } from "../api";
import { invalidate } from "../data";
import { removeSet, renameSet, type SetRef } from "../store";
import { Icon } from "./Icon";
import { Modal, useToast } from "./ui";

/** Rename (server + local) and delete dialogs, shared by the library and set pages. */
export function useSetDialogs() {
  const [dialog, setDialog] = useState<{ kind: "rename" | "remove"; set: SetRef } | null>(null);
  return {
    rename: (set: SetRef) => setDialog({ kind: "rename", set }),
    remove: (set: SetRef) => setDialog({ kind: "remove", set }),
    node: dialog && (
      <>
        {dialog.kind === "rename" && <RenameDialog set={dialog.set} onClose={() => setDialog(null)} />}
        {dialog.kind === "remove" && <RemoveDialog set={dialog.set} onClose={() => setDialog(null)} />}
      </>
    ),
  };
}

function RenameDialog({ set, onClose }: { set: SetRef; onClose: () => void }) {
  const [name, setName] = useState(set.name);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const toast = useToast();
  const save = async () => {
    const n = name.trim();
    if (!n) return;
    setBusy(true);
    try {
      await api.renameWorkspace(set.token, n);
      renameSet(set.id, n);
      invalidate(set.id);
      toast("Renamed");
      onClose();
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  };
  return (
    <Modal title="Rename set" onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); save(); }}>
        <input className="field plain" style={{ marginTop: 14 }} autoFocus maxLength={100} value={name} onChange={(e) => setName(e.target.value)} aria-label="Set name" />
        {err && <div className="err">{err}</div>}
        <div className="actions">
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy || !name.trim()}>Save</button>
        </div>
      </form>
    </Modal>
  );
}

function RemoveDialog({ set, onClose }: { set: SetRef; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const toast = useToast();
  const remove = async () => {
    setBusy(true);
    setErr("");
    try {
      await api.deleteWorkspace(set.token);
    } catch (e) {
      // 401: the server no longer has this set, so only the local entry is left.
      if (!(e instanceof ApiError && e.status === 401)) {
        setErr((e as Error).message);
        setBusy(false);
        return;
      }
    }
    removeSet(set.id);
    invalidate(set.id);
    toast("Set deleted");
    onClose();
  };
  return (
    <Modal title="Delete set?" onClose={onClose}>
      <p>
        “{set.name}” and all its material, quizzes and chat will be permanently deleted. This can't be undone.
      </p>
      {err && <div className="err">{err}</div>}
      <div className="actions">
        <button className="btn ghost" onClick={onClose}>Cancel</button>
        <button className="btn danger" disabled={busy} onClick={remove}>
          <Icon name="trash" size={18} /> {busy ? "Deleting…" : "Delete"}
        </button>
      </div>
    </Modal>
  );
}
