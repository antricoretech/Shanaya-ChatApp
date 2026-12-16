'use client';

import { FormEvent, useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels } from '../../../lib/api/account-client';
import { Modal } from '../Modal';

type MemoryStatus = ApiModels['MemoryStatusOutput'] & { automatic_memory_enabled?: boolean };
type Memory = Omit<ApiModels['MemoryOutput'], 'origin'> & { origin?: string };
type SearchResult = ApiModels['MemorySearchResult'];
type Category = Memory['category'];

const categories: Category[] = ['preference', 'fact', 'boundary', 'goal', 'other'];

export function AccountPrivateMemory() {
  const { transport } = useAuth();
  const [status, setStatus] = useState<MemoryStatus | null>(null);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [category, setCategory] = useState<Category>('other');
  const [editing, setEditing] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editContent, setEditContent] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [confirmRevokeOpen, setConfirmRevokeOpen] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [revokeError, setRevokeError] = useState('');

  const load = async () => {
    try {
      const result = await transport.request<MemoryStatus>('/private-memory/status');
      setStatus(result);
      if (result.consented) setMemories(await transport.request<Memory[]>('/private-memory'));
      else setMemories([]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Private memory status could not be loaded.');
    }
  };
  useEffect(() => { void load(); }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps

  const perform = async (work: () => Promise<void>) => {
    setBusy(true); setError(''); setNotice('');
    try { await work(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Please try again.'); }
    finally { setBusy(false); }
  };

  const optIn = () => void perform(async () => {
    if (!password) throw new Error('Confirm your current password before opting in.');
    const auth = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', {
      method: 'POST', body: { password } satisfies ApiModels['PasswordInput'],
    });
    transport.setCsrf(auth.csrf_token);
    const next = await transport.request<MemoryStatus>('/private-memory/consent', {
      method: 'PUT', body: { enabled: true, policy_version: status?.policy_version } satisfies ApiModels['MemoryConsentInput'],
    });
    setStatus(next); setPassword(''); setNotice('Private memory is enabled for this account.');
  });

  const confirmRevoke = async () => {
    setRevoking(true);
    setRevokeError('');
    try {
      const next = await transport.request<MemoryStatus>('/private-memory/consent', {
        method: 'PUT',
        body: { enabled: false } satisfies ApiModels['MemoryConsentInput'],
      });
      setStatus(next);
      setMemories([]);
      setSearchResults([]);
      setConfirmRevokeOpen(false);
      setNotice('Private memory was turned off and all saved notes were permanently deleted.');
    } catch (reason) {
      setRevokeError(reason instanceof Error ? reason.message : 'Failed to turn off private memory. Please try again.');
    } finally {
      setRevoking(false);
    }
  };

  const enableSemantic = () => void perform(async () => {
    if (!password) throw new Error('Confirm your current password before enabling local semantic search.');
    const auth = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', {
      method: 'POST', body: { password } satisfies ApiModels['PasswordInput'],
    });
    transport.setCsrf(auth.csrf_token);
    const next = await transport.request<MemoryStatus>('/private-memory/semantic-consent', {
      method: 'PUT', body: { enabled: true, policy_version: status?.semantic_policy_version } satisfies ApiModels['MemorySemanticConsentInput'],
    });
    setStatus(next); setPassword('');
    setNotice('Local semantic search is enabled. Existing notes were indexed on this device.');
  });

  const disableSemantic = () => void perform(async () => {
    if (!window.confirm('Turn off semantic search and delete saved embeddings? Your manually saved notes will remain.')) return;
    const next = await transport.request<MemoryStatus>('/private-memory/semantic-consent', {
      method: 'PUT', body: { enabled: false } satisfies ApiModels['MemorySemanticConsentInput'],
    });
    setStatus(next); setSearchResults([]); setNotice('Semantic search is off; saved notes remain.');
  });

  const search = (event: FormEvent) => { event.preventDefault(); void perform(async () => {
    const result = await transport.request<SearchResult[]>('/private-memory/search', {
      method: 'POST', body: { query: searchQuery, limit: 3 } satisfies ApiModels['MemorySearchInput'],
    });
    setSearchResults(result);
  }); };

  const create = (event: FormEvent) => { event.preventDefault(); void perform(async () => {
    const item = await transport.request<Memory>('/private-memory', {
      method: 'POST', body: { title, content, category } satisfies ApiModels['MemoryCreate'],
    });
    setMemories(current => [item, ...current]); setTitle(''); setContent(''); setCategory('other');
    setStatus(current => current ? { ...current, stored_count: current.stored_count + 1 } : current);
    setNotice('Your note was saved.');
  }); };

  const saveEdit = (id: string) => void perform(async () => {
    const item = await transport.request<Memory>(`/private-memory/${id}`, {
      method: 'PATCH', body: { title: editTitle, content: editContent } satisfies ApiModels['MemoryUpdate'],
    });
    setMemories(current => current.map(value => value.id === id ? item : value)); setEditing(null); setNotice('Your note was updated.');
  });

  const remove = (id: string) => void perform(async () => {
    if (!window.confirm('Permanently delete this saved note?')) return;
    await transport.request<void>(`/private-memory/${id}`, { method: 'DELETE' });
    setMemories(current => current.filter(value => value.id !== id));
    setStatus(current => current ? { ...current, stored_count: Math.max(0, current.stored_count - 1) } : current);
    setNotice('Your note was deleted.');
  });

  const toggleAutoMemory = async (enabled: boolean) => {
    await perform(async () => {
      const next = await transport.request<MemoryStatus>('/private-memory/auto-memory', {
        method: 'PUT',
        body: { enabled },
      });
      setStatus(next);
      setNotice(enabled ? 'Automatic memory extraction enabled.' : 'Automatic memory extraction paused.');
    });
  };

  const exportMemories = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(memories, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', `shanaya-memories-${new Date().toISOString().slice(0, 10)}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
    setNotice('Memories exported to JSON.');
  };

  return <section className="panel space-y-5 p-6" aria-labelledby="private-memory-heading">
    <div><h3 id="private-memory-heading" className="font-semibold">Private memory</h3>
      <p className="muted mt-2 text-sm leading-6">Private memory is optional and stores only notes you enter yourself. Note titles and contents are encrypted in the local Shanaya database on this Mac. Category and origin metadata are not encrypted. Notes are not created from conversations and are not used in Shanaya’s AI responses, chat, or retrieval. You can review, edit, export, or delete notes and turn off private memory. Turning it off deletes notes from the active account database; separate local backups are not changed and may retain encrypted copies under the owner’s backup-retention policy. The encryption key is stored separately; notes in a restored backup cannot be read without its recovery copy. Do not save passwords, payment details, or information you do not want retained.</p></div>
    {!status ? <p role="status" className="muted text-sm">{error || 'Checking private memory availability…'}</p> : !status.available ?
      <div className="rounded-xl border border-white/10 bg-charcoal/60 p-4 text-sm"><p>Not available yet. This optional local feature stays off until the owner completes key-recovery and backup-retention setup.</p><p className="muted mt-2">Your existing chats continue without memory. {status.consented ? 'Previously saved notes remain encrypted; you can still review and delete them below.' : 'No notes are stored.'}</p>
        {status.consented && <><div className="mt-4 space-y-3">{memories.map(item => <article key={item.id} className="rounded-xl border border-white/10 p-3"><div className="flex items-start justify-between gap-3"><div><h4 className="font-medium">{item.title}</h4><p className="muted mt-1 text-xs">{item.category}</p></div><button className="text-sm text-[#f2a6ad] underline" disabled={busy} onClick={() => remove(item.id)}>Delete</button></div><p className="mt-2 whitespace-pre-wrap text-sm">{item.content}</p></article>)}</div><button className="mt-4 text-sm text-[#f2a6ad] underline" disabled={busy} onClick={() => { setRevokeError(''); setConfirmRevokeOpen(true); }}>Turn off and delete all saved notes</button></>}
      </div> : <>
        <p className="muted text-xs">Policy {status.policy_version} · AI retrieval {status.retrieval_active ? 'active' : 'off'} · {status.stored_count} saved notes</p>
        {!status.consented ? <div className="space-y-4 rounded-xl border border-white/10 p-4">
          <p className="text-sm leading-6">Opting in stores only notes you enter here or non-sensitive preferences Shanaya naturally remembers. You can review, edit, export, or delete them at any time. Turning this off deletes notes from the active account database; separate local backups are not changed and may retain encrypted copies. Semantic search remains off and requires separate approval and consent.</p>
          <label className="block text-sm">Confirm current password to opt in<input className="input mt-2" type="password" autoComplete="current-password" value={password} maxLength={128} onChange={event => setPassword(event.target.value)}/></label>
          <button className="btn btn-primary" disabled={busy || !password} onClick={optIn}>Opt in to private memory</button>
        </div> : <>
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 rounded-xl border border-white/10 bg-charcoal/40 p-4">
            <div>
              <h4 className="text-sm font-medium">Automatic Preference Memory</h4>
              <p className="muted mt-1 text-xs leading-5">When enabled, Shanaya automatically remembers your stated non-sensitive preferences (beverage, hobbies, city, name) without manual note entry. Sensitive/intimate disclosures are never stored.</p>
            </div>
            <button
              type="button"
              className={`btn text-xs shrink-0 ${status.automatic_memory_enabled ?? true ? 'btn-primary' : 'btn-outline'}`}
              disabled={busy}
              onClick={() => void toggleAutoMemory(!(status.automatic_memory_enabled ?? true))}
            >
              {status.automatic_memory_enabled ?? true ? 'Auto-Memory: On' : 'Auto-Memory: Off'}
            </button>
          </div>

          <form onSubmit={create} className="grid gap-3 rounded-xl border border-white/10 p-4">
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-medium">Add a note yourself</h4>
              {memories.length > 0 && (
                <button type="button" className="text-xs text-blush underline" onClick={exportMemories}>
                  Export All (JSON)
                </button>
              )}
            </div>
            <label className="text-sm">Title<input className="input mt-2" required maxLength={80} value={title} onChange={event => setTitle(event.target.value)}/></label>
            <label className="text-sm">Note<textarea className="input mt-2 min-h-24" required maxLength={500} value={content} onChange={event => setContent(event.target.value)}/></label>
            <label className="text-sm">Category<select className="input mt-2" value={category} onChange={event => setCategory(event.target.value as Category)}>{categories.map(item => <option key={item} value={item}>{item[0].toUpperCase() + item.slice(1)}</option>)}</select></label>
            <button className="btn btn-primary justify-self-start" disabled={busy}>Save note</button>
          </form>
          <div className="space-y-3">{memories.map(item => <article key={item.id} className="rounded-xl border border-white/10 p-4">
            {editing === item.id ? <div className="space-y-3"><label className="block text-sm">Title<input className="input mt-2" maxLength={80} value={editTitle} onChange={event => setEditTitle(event.target.value)}/></label><label className="block text-sm">Note<textarea className="input mt-2 min-h-24" maxLength={500} value={editContent} onChange={event => setEditContent(event.target.value)}/></label><div className="flex gap-3"><button className="btn btn-primary" disabled={busy} onClick={() => saveEdit(item.id)}>Save changes</button><button className="btn btn-ghost" disabled={busy} onClick={() => setEditing(null)}>Cancel</button></div></div> : <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-medium">{item.title}</h4>
                    {item.origin === 'auto_extracted' && (
                      <span className="rounded bg-purple-900/60 px-1.5 py-0.5 text-[10px] text-purple-200 uppercase tracking-wider font-medium">Auto</span>
                    )}
                  </div>
                  <p className="muted mt-1 text-xs">{item.category} · updated {new Date(item.updated_at).toLocaleDateString()}</p>
                </div>
                <div className="flex gap-3 text-sm"><button className="text-blush underline" disabled={busy} onClick={() => { setEditTitle(item.title); setEditContent(item.content); setEditing(item.id); }}>Edit</button><button className="text-[#f2a6ad] underline" disabled={busy} onClick={() => remove(item.id)}>Delete</button></div>
              </div>
              <p className="mt-3 whitespace-pre-wrap text-sm leading-6">{item.content}</p>
            </>}
          </article>)}{status.stored_count === 0 && <p className="muted text-sm">You have no saved notes.</p>}</div>
          {status.semantic_available && <section className="space-y-4 rounded-xl border border-white/10 p-4" aria-label="Local semantic search">
            <div><h4 className="text-sm font-medium">Private semantic search</h4>
              <p className="muted mt-2 text-xs leading-5">Optional and separate from saving notes. With your consent, note text and searches are processed only by the pinned CPU embedding worker on this Mac. Encrypted vectors are stored with your notes. This does not add memories to Shanaya’s chat or global retrieval. Turning this off deletes vectors and keeps your notes.</p></div>
            {!status.semantic_consented ? <div className="space-y-3">
              <label className="block text-sm">Confirm current password to enable semantic processing<input className="input mt-2" type="password" autoComplete="current-password" value={password} maxLength={128} onChange={event => setPassword(event.target.value)}/></label>
              <button className="btn btn-outline" disabled={busy || !password} onClick={enableSemantic}>Enable local semantic search</button>
            </div> : <>
              <form onSubmit={search} className="flex flex-col gap-3 sm:flex-row">
                <label className="min-w-0 flex-1 text-sm">Search your saved notes<input className="input mt-2" value={searchQuery} maxLength={500} onChange={event => setSearchQuery(event.target.value)}/></label>
                <button className="btn btn-outline self-end" disabled={busy || !searchQuery.trim()}>Search notes</button>
              </form>
              <div className="space-y-2">{searchResults.map(result => <article key={result.memory.id} className="rounded-xl border border-white/10 p-3">
                <div className="flex items-center justify-between gap-3"><h5 className="text-sm font-medium">{result.memory.title}</h5><span className="muted text-xs">Similarity {result.similarity.toFixed(3)}</span></div>
                <p className="muted mt-2 whitespace-pre-wrap text-sm">{result.memory.content}</p>
              </article>)}{searchResults.length === 0 && searchQuery && <p className="muted text-sm">No matching saved notes yet.</p>}</div>
              <button className="text-sm text-[#f2a6ad] underline" disabled={busy} onClick={disableSemantic}>Turn off semantic search and delete embeddings</button>
            </>}
          </section>}
          <button className="text-sm text-[#f2a6ad] underline" disabled={busy} onClick={() => { setRevokeError(''); setConfirmRevokeOpen(true); }}>Turn off and delete all saved notes</button>
        </>}
      </>}
    {notice && <p role="status" className="text-sm text-blush">{notice}</p>}
    {error && <p role="alert" className="text-sm text-[#f2a6ad]">{error}<button className="ml-2 underline" onClick={() => { setError(''); void load(); }}>Retry</button></p>}

    <Modal
      open={confirmRevokeOpen}
      title="Turn off private memory?"
      onClose={() => { if (!revoking) { setConfirmRevokeOpen(false); setRevokeError(''); } }}
      className="max-w-lg p-6 sm:p-8"
      labelledBy="revoke-memory-title"
    >
      <div className="space-y-5 pt-3">
        <div className="flex items-center gap-3 text-[#f2a6ad]">
          <AlertTriangle size={24} className="shrink-0" />
          <h2 id="revoke-memory-title" className="font-serif text-2xl sm:text-3xl text-ivory">
            Turn off private memory?
          </h2>
        </div>

        <div id="revoke-memory-description" className="space-y-3 rounded-xl border border-[#f2a6ad]/30 bg-[#2a1720]/80 p-4 text-sm leading-6">
          <p className="font-medium text-[#f2a6ad]">
            Warning: This action permanently deletes your personal data.
          </p>
          <ul className="list-disc space-y-2 pl-5 text-gray-200">
            <li>
              <strong>Permanent deletion:</strong> Disabling private memory immediately and permanently deletes all saved personal memory notes from primary account storage.
            </li>
            <li>
              <strong>Irreversible:</strong> This deletion cannot be undone or restored through the application.
            </li>
            <li>
              <strong>Conversational impact:</strong> Shanaya will no longer have access to or use these memory notes in future conversations.
            </li>
            <li>
              <strong>Chat history preserved:</strong> Your existing chat history is a separate data category and is not deleted.
            </li>
          </ul>
        </div>

        {revokeError && (
          <p role="alert" className="rounded-lg border border-[#f2a6ad]/40 bg-[#3d1a24] p-3 text-sm text-[#f2a6ad]">
            {revokeError}
          </p>
        )}

        <div className="flex flex-col-reverse gap-3 pt-2 sm:flex-row sm:justify-end">
          <button
            type="button"
            className="btn btn-ghost border border-white/20 text-ivory hover:bg-white/10"
            disabled={revoking}
            onClick={() => { setConfirmRevokeOpen(false); setRevokeError(''); }}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn bg-[#c24155] text-white hover:bg-[#a63445] disabled:opacity-50"
            disabled={revoking}
            onClick={() => void confirmRevoke()}
          >
            {revoking ? 'Deleting memories…' : 'Permanently delete memories and turn off'}
          </button>
        </div>
      </div>
    </Modal>
  </section>;
}
