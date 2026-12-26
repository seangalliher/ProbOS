# BF-1137 and BF-1138 -- a message the vessel did not answer says so; held words are never lost or sent to the wrong chat

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 1, the repair of contract review round 1 (nine findings adopted, one adapted).

**Status:** revision 1, after contract review round 1 (one P2, nine P3)
**Issue:** #2034 (stays open)
**Depends on:** BF-1135 (`c65ba64f5`), merged first
**Tests:** 34 new runs, 4 ported cases, none retired
**Tree of every anchor:** `c65ba64f5`, `HEAD:ui` = `bf2a71885e3f`. Re-read the anchors of `ProfileChatTab.tsx`, `DECISIONS.md` and `PROGRESS.md` after BF-1135 merges.

## 0. Scope

One prompt, two repairs, in this order.

- **BF-1137:** when the vessel does not answer a send, answers it with an error, or gives an answer this page cannot handle, a line above the composer of the chat it was sent in says so.
- **BF-1138:** words the open mic holds are sent to the chat they were said in, or handed back to it.

BF-1138's blocks apply on top of BF-1137's. BF-1137 needs nothing from BF-1138, so BF-1138 can be dropped at a review brake.

UI and documents only. Production files: **PT** = `ui/src/components/profile/ProfileChatTab.tsx` and **ST** = `ui/src/store/useStore.ts`. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes, and the conversation controller does not change.

## 1. Problem

**BF-1137**

- When a 1:1 send fails, the catch (PT:2461) writes `(communication error)` into the agent's buffer. A chat with a thread shows its thread's rows, so he sees nothing. A room does the same (PT:2276, F276).
- `res.ok` is never checked on the 1:1 path (PT:2319). An error answer with JSON reads as the agent's `(no response)`. One of them is the 409 for a crew member the Captain stopped, whose explanation is thrown away. An error answer without JSON falls into the silent catch.
- A fault after the reply was read (F343) also ends in that catch and claims a communication error.

**BF-1138**

- When the arm ends, held words vanish (PT:2574, PT:2586). It ends when he picks another crew member, changes the mic mode, starts or ends a call, switches call audio off, or closes the tab.
- The thread fence compares the last render (PT:2548), while `sendText` reads the store (PT:1985). In between, words said in one chat can go to another.
- Words said before a chat has a thread are not fenced at all (PT:2562).
- `sendingRef` is set by an effect (PT:1410), so two transcripts before one render are both posted.
- A room send's `finally` (PT:2282) runs after the reveal and can end his next send.
- The first answer in a chat without a thread moves the view to the thread's draft, and the text in the composer stays behind.
- The room's error branch (PT:2138) loses a typed message if the composer was refilled, and restores to the last render's chat.

## 2. Solution

### BF-1137: rules

1. **The line.** When the vessel does not answer, answers a 1:1 message with an error, or gives an answer this page fails to handle, one line in the `error` field of that chat's composer draft says so, and his message stays in the chat. A failure notice is never a row in the agent's name and is never spoken. A reply this page had already received stays. (F-4)
   - **No answer:** `No answer from the vessel. Your message may not have arrived.` (F-1, F-2)
   - **An answer that is not OK and is no refusal, in a 1:1 chat:** `The vessel answered with an error (status N): <its words>`. Without words it reads `The vessel answered with an error (status N). Your message may not have been handled.` (F-1, V-O3)
   - **A fault after an answer arrived:** `The vessel answered, but this page failed to handle the reply.` (F-3, F-4)
   - **An OK 1:1 answer with no text** stays `(no response)`, because the agent did answer. (F-5)
   - **An OK room answer with no `per_agent_replies`** keeps today's behaviour: his message, no agent row and no line.
2. **The text is not restored** to the composer when there was no answer, nor after a 1:1 answer with an error: the message may have arrived, and a second send would double it. A room message answered with an error keeps today's restore, so it leaves the room and goes back to the composer.
3. **It belongs to its chat.** It is not shown elsewhere, and it is there when he comes back. (F-6)
4. **The next send in that chat takes it down** when it starts, typed or spoken. (F-6)
5. **A typed and a spoken send follow the same rules.** (F-1, F-2)

### BF-1138: rules

1. **`sendingRef` is written when a send starts and when it ends,** not at a render. The guard reads it. (H-7)
2. **A send ends only itself.** (H-8)
3. **The fence names chats by their draft key,** read from the store at the moment of use, as `sendText` does. A chat with no thread is the crew member's 1:1 chat, whatever thread that has by now. (H-5, H-6, H-11, O-7, O-8)
4. **When the arm ends, held words go back, never out.** If all of them were said in one chat and its composer has no text, they become its text. Otherwise the line in the chat of the last of them reads `Not sent: the open mic ended while your words waited. You said: "…"`. (H-1 to H-5)
5. **The first thread of a chat takes the draft written before it,** unless that thread's draft has text or attachments. (H-5, S-1, S-2)
6. **A room message answered with an error** goes back to the room's draft. Beside other text, the line repeats it. (H-9, H-10)

**Limits**

- The line is one slot, shared with the attachment errors. A newer line, the next send in that chat, an upload that succeeds or the start of a screen capture replaces or clears it. The next send now also clears an old attachment error in a 1:1 chat. A held word that is only on the line goes with it.
- The attachments of a failed 1:1 send must be attached again.
- His message in a failed send is this page's own row. A reload drops it if the vessel never stored it.
- A request that never settles still shows nothing.
- The line has no screen-reader role, as today.
- A long line wraps, a long unbroken word included, and scrolls within its box, which is at most 96 px high. This is read from the styles. It is not a browser measurement until the probe runs (section 12, P-5b).
- Press-to-talk still overwrites the composer's text, returned words included.
- Words still being transcribed belong to the chat that is open when their text arrives.
- If he starts a New chat with Yeo from the sidebar while Yeo's chat has no thread, that chat's waiting words and draft go to the new chat.
- A file still uploading when the first thread arrives lands under the old key, as today.
- Two mounts of the tab do not share `sendingRef`.

### Rejected

| Alternative | Why not |
|---|---|
| F276's filed repair: remove his row and restore the text | the message may have arrived; it invites a second copy |
| a system or agent row in the transcript | a reload drops it, and an agent row is posted back as history |
| the crew-scope notice slot | keyed by agent, dies with the tab, does not follow the chat |
| appending held words to a typed draft | he could send words he did not put there |
| keeping the arm alive across a switch, or changing the controller | the arm belongs to one crew member; the tab can hand the words back alone |
| keeping the `sending` effect beside the synchronous writes | an ended send's effect can clear the ref of a newer one |

## 3. The change

Apply blocks byte for byte, in this order. Each SEARCH occurs once in its file at the moment it is applied. No two blocks of one BF overlap.

### BF-1137, PT

**PA-1**

```
<<<<<<< SEARCH
import { crewScopeFetch, crewScopeRefusal, jsonPost, readJson } from '../../utils/crewScopeFetch';
=======
import { crewScopeFetch, crewScopeRefusal, errorCode, errorMessage, jsonPost, readJson } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**PA-2**

```
<<<<<<< SEARCH
  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);
}
=======
  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);
}

// BF-1137 (#2034): what the line above the composer says about a send that got no reply.
const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const ANSWER_NOT_HANDLED = 'The vessel answered, but this page failed to handle the reply.';

/** An answer that is not OK, with the vessel's own words when it gave some. */
function errorAnswerLine(status: number, body: unknown): string {
  const words = errorMessage(body) ?? errorCode(body);
  return `The vessel answered with an error (status ${status})${words ? `: ${words}` : '. Your message may not have been handled.'}`;
}

/** The `composerDrafts` key of a chat: its thread's, or, for a chat that had none, that of the crew member's 1:1 chat as
 *  it is now. */
function composerOwnerOf(agentId: string, threadId: string | undefined): string {
  const known = threadId ?? useStore.getState().threadIdByAgent.get(agentId);
  return known ? `thread:${known}` : `agent:${agentId}`;
}
>>>>>>> REPLACE
```

**PA-3**

```
<<<<<<< SEARCH
    const crewScopeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this send is now the latest attempt
=======
    const crewScopeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this send is now the latest attempt
    // BF-1137 (#2034): a send that gets no reply says so in the draft of the chat it was sent in. The start of a send takes
    // down the line that is there.
    let answered = false;
    const showSendLine = (line: string | null): void => {
      useStore.getState().updateComposerDraft(
        composerOwnerOf(requestAgentId, requestThreadId), (draft) => ({ ...draft, error: line }),
      );
    };
    if (useStore.getState().composerDrafts.get(composerOwnerOf(requestAgentId, requestThreadId))?.error) showSendLine(null);
>>>>>>> REPLACE
```

**PA-4**

```
<<<<<<< SEARCH
            metadata: { client_message_id: clientMessageId },
          });
          if (!res.ok) {
=======
            metadata: { client_message_id: clientMessageId },
          });
          answered = true; // BF-1137: a fault from here on is this page's
          if (!res.ok) {
>>>>>>> REPLACE
```

**PA-5**

```
<<<<<<< SEARCH
          const data = await res.json();
          setAttachError(null);
=======
          const data = await res.json();
>>>>>>> REPLACE
```

**PA-6**

```
<<<<<<< SEARCH
          setGroupTyping(null);
          useStore.getState().addAgentMessage(requestAgentId, 'agent', '(communication error)');
=======
          setGroupTyping(null);
          showSendLine(answered ? ANSWER_NOT_HANDLED : NO_ANSWER); // BF-1137: his message stays in the room
>>>>>>> REPLACE
```

**PA-7**

```
<<<<<<< SEARCH
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, requestBody); // BF-1102: the page's crew-scope token
      const data = await res.json();
=======
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, requestBody); // BF-1102: the page's crew-scope token
      answered = true; // BF-1137: a fault from here on is not the vessel's silence
      const data = res.ok ? await res.json() : await readJson(res); // BF-1137: an error's body may not be JSON
>>>>>>> REPLACE
```

**PA-8**

```
<<<<<<< SEARCH
        setCrewScopeNotice({ agentId: requestAgentId, text: sendRefusal });
        return;
      }
=======
        setCrewScopeNotice({ agentId: requestAgentId, text: sendRefusal });
        return;
      }
      // BF-1137 (#2034): any other answer that is not OK is the vessel's too, never the agent's '(no response)'.
      if (!res.ok) {
        showSendLine(errorAnswerLine(res.status, data));
        return;
      }
>>>>>>> REPLACE
```

**PA-9**

```
<<<<<<< SEARCH
    } catch {
      useStore.getState().addAgentMessage(requestAgentId, 'agent', '(communication error)');
    } finally {
=======
    } catch {
      showSendLine(answered ? ANSWER_NOT_HANDLED : NO_ANSWER); // BF-1137: never a row in the agent's name
    } finally {
>>>>>>> REPLACE
```

**PA-10**

```
<<<<<<< SEARCH
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner, beginTurn, settleTurn]);
=======
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, composerOwner, beginTurn, settleTurn]);
>>>>>>> REPLACE
```

**PA-11**

```
<<<<<<< SEARCH
          {attachError && (
            <span style={{ color: '#ff8080' }}>{attachError}</span>
=======
          {/* The draft's one red line: an attachment's error, or what became of a send (BF-1137). It wraps, and a long one scrolls in its box. */}
          {attachError && (
            <span style={{ color: '#ff8080', maxHeight: 96, overflowY: 'auto', overflowWrap: 'anywhere' }}>{attachError}</span>
>>>>>>> REPLACE
```

### BF-1138, PT

**PB-1**

```
<<<<<<< SEARCH
  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the open mic holds through it)
=======
  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the open mic holds through it); written as a send starts and ends (BF-1138)
>>>>>>> REPLACE
```

**PB-2**

```
<<<<<<< SEARCH
  const claimStartedCall = useCallback((tid: string): void => {
    if (!callMountedRef.current) return;
    const state = useStore.getState();
    const viewThread = resolveProfileThreadId(
      outputPolicyThreadIdRef.current, state.activeProfileThreadId, state.threadIdByAgent, outputPolicyAgentIdRef.current,
    );
    if (viewThread !== tid) return;
=======
  /** The open thread as ``sendText`` resolves it now: from the store, not from the last render (BF-1138). */
  const openThreadNow = useCallback((): string | undefined => {
    const state = useStore.getState();
    return resolveProfileThreadId(
      outputPolicyThreadIdRef.current, state.activeProfileThreadId, state.threadIdByAgent, outputPolicyAgentIdRef.current,
    );
  }, []);
  const claimStartedCall = useCallback((tid: string): void => {
    if (!callMountedRef.current) return;
    if (openThreadNow() !== tid) return;
>>>>>>> REPLACE
```

**PB-3**

```
<<<<<<< SEARCH
    if (!callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
  }, []);
=======
    if (!callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
  }, [openThreadNow]);
>>>>>>> REPLACE
```

**PB-4**

```
<<<<<<< SEARCH
  useEffect(() => {
    sendingRef.current = sending;
  }, [sending]);
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays: ``true`` while this agent's reply plays in a call with
=======
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays: ``true`` while this agent's reply plays in a call with
>>>>>>> REPLACE
```

**PB-5**

```
<<<<<<< SEARCH
    if (sending || progressSendRef.current) {
=======
    if (sendingRef.current || progressSendRef.current) {
>>>>>>> REPLACE
```

**PB-6**

```
<<<<<<< SEARCH
    setSending(true);
=======
    sendingRef.current = true; // BF-1138: at once, so speech heard before the next render is held
    setSending(true);
>>>>>>> REPLACE
```

**PB-7**

```
<<<<<<< SEARCH
    const sendGeneration = greetTokenRef.current;
=======
    const sendGeneration = greetTokenRef.current;
    // BF-1138 (#2034): a send ends only itself. A room's next send can start while this one still reveals its replies.
    const endSend = (): void => {
      if (crewScopeAttemptRef.current !== crewScopeAttempt) return; // a newer send has begun
      sendingRef.current = false;
      setSending(false);
    };
>>>>>>> REPLACE
```

**PB-8**

```
<<<<<<< SEARCH
            state.updateComposerDraft(composerOwner, draft => ({
=======
            state.updateComposerDraft(composerOwnerOf(requestAgentId, groupThreadId), draft => ({
>>>>>>> REPLACE
```

**PB-9**

```
<<<<<<< SEARCH
              // BF-1135: his spoken words go into an empty composer (`text` above); beside a typed draft this line repeats them.
=======
              // BF-1135, BF-1138: his words go into an empty composer (`text` above); beside text that is already there (a
              // typed draft, or held words handed back while a typed send waited) this line repeats them.
>>>>>>> REPLACE
```

**PB-10**

```
<<<<<<< SEARCH
                + (openMic && draft.text ? ' You said: "' + text + '"' : ''),
=======
                + (draft.text && text ? (openMic ? ' You said: "' : ' You wrote: "') + text + '"' : ''),
>>>>>>> REPLACE
```

**PB-11**

```
<<<<<<< SEARCH
          // no longer gated on it. The `finally` setSending(false) remains a
          // harmless idempotent safety for the error path.
          setSending(false);
=======
          // no longer gated on it. The `finally` ends this send again, for the
          // error path; it leaves a newer send alone (BF-1138).
          endSend();
>>>>>>> REPLACE
```

**PB-12**

```
<<<<<<< SEARCH
        } finally {
          setSending(false);
        }
=======
        } finally {
          endSend();
        }
>>>>>>> REPLACE
```

**PB-13**

```
<<<<<<< SEARCH
      setSending(false);
      if (callTurn !== null) settleTurn(callTurn, callReplied); // AD-1434
=======
      endSend();
      if (callTurn !== null) settleTurn(callTurn, callReplied); // AD-1434
>>>>>>> REPLACE
```

**PB-14**

```
<<<<<<< SEARCH
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, composerOwner, beginTurn, settleTurn]);
=======
  }, [agentId, threadId, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, beginTurn, settleTurn]);
>>>>>>> REPLACE
```

**PB-15**

```
<<<<<<< SEARCH
    // The open thread is read from the tab's last render (``transcriptOwnerRef``) and is not a dependency: a re-arm
    // would drop held speech.
=======
    // The open thread is read when it is needed (``openThreadNow``) and is not a dependency: a re-arm would end the wait
    // of held speech and hand it back.
>>>>>>> REPLACE
```

**PB-16**

```
<<<<<<< SEARCH
    const heldIn: string[] = []; // BF-1135: the thread open at each of his held utterances
=======
    // BF-1135, BF-1138: the thread open at each of his held utterances (none: the chat had no thread yet), and their text
    // as the controller joined it. Empty once the words were sent, named or handed back.
    const heldIn: Array<string | undefined> = [];
    let heldWords = '';
    // BF-1138 (#2034): the arm ends while his words wait. They go back to the chat they were said in, unsent: into its
    // composer when that has no text, else onto the line above it. Words from several chats are named in the last one.
    const returnHeldWords = (): void => {
      setHeldUtterance(null);
      const owners = heldIn.splice(0).map((id) => composerOwnerOf(armAgentId, id));
      if (owners.length === 0) return;
      const oneChat = new Set(owners).size === 1;
      useStore.getState().updateComposerDraft(owners[owners.length - 1], (draft) => (
        oneChat && !draft.text
          ? { ...draft, text: heldWords }
          : { ...draft, error: `Not sent: the open mic ended while your words waited. You said: "${heldWords}"` }));
    };
>>>>>>> REPLACE
```

**PB-17**

```
<<<<<<< SEARCH
        const heldThreads = heldIn.splice(0);
        // BF-1135: held words are fenced against the thread from the tab's last render. The controller joins them into one
        // text, so one utterance said elsewhere keeps all of it back. Words said before the chat had a thread name none:
        // the first answer names one.
        if (heldThreads.some((id) => id !== transcriptOwnerRef.current.threadId)) {
=======
        const heldThreads = heldIn.splice(0);
        // BF-1135, BF-1138: held words go only to the chat they were said in, which is compared with the chat ``sendText``
        // resolves now. The controller joins them into one text, so one utterance said elsewhere keeps all of it back.
        // Words said before the chat had a thread belong to the crew member's 1:1 chat, whose thread the first answer names.
        const openChat = composerOwnerOf(outputPolicyAgentIdRef.current, openThreadNow());
        if (heldThreads.some((id) => composerOwnerOf(armAgentId, id) !== openChat)) {
>>>>>>> REPLACE
```

**PB-18**

```
<<<<<<< SEARCH
        const saidIn = transcriptOwnerRef.current.threadId;
        if (text !== null && saidIn !== undefined) heldIn.push(saidIn);
        setHeldUtterance(text);
=======
        if (text !== null) {
          heldIn.push(openThreadNow());
          heldWords = text;
        }
        setHeldUtterance(text);
>>>>>>> REPLACE
```

**PB-19**

```
<<<<<<< SEARCH
        if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
=======
        if (state === 'inactive') returnHeldWords(); // BF-1088, BF-1138: the arm's held line ends with it, the words go back
>>>>>>> REPLACE
```

**PB-20**

```
<<<<<<< SEARCH
      setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
=======
      returnHeldWords(); // BF-1088, BF-1138: also when the controller's 'inactive' was coalesced (BF-918's R21)
>>>>>>> REPLACE
```

**PB-21**

```
<<<<<<< SEARCH
  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);
=======
  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn, openThreadNow]);
>>>>>>> REPLACE
```

**PB-22**

```
<<<<<<< SEARCH
          {/* The draft's one red line: an attachment's error, or what became of a send (BF-1137). It wraps, and a long one scrolls in its box. */}
=======
          {/* The draft's one red line: an attachment's error, what became of a send (BF-1137), or held words that went back (BF-1138). It wraps, and a long one scrolls in its box. */}
>>>>>>> REPLACE
```

### BF-1138, ST

**SB-1**

```
<<<<<<< SEARCH
  setThreadForAgent: (agentId, threadId) => {
    const next = new Map(get().threadIdByAgent);
    next.set(agentId, threadId);
    set({ threadIdByAgent: next });
  },
=======
  setThreadForAgent: (agentId, threadId) => set((state) => {
    const threadIdByAgent = new Map(state.threadIdByAgent);
    threadIdByAgent.set(agentId, threadId);
    // BF-1138 (#2034): the first thread of a chat takes the composer draft written before it, unless the thread's own draft
    // has text or attachments. An upload still running reports to the old key, so its count stays there.
    const cold = state.threadIdByAgent.has(agentId) ? undefined : state.composerDrafts.get(`agent:${agentId}`);
    if (!cold || !(cold.text || cold.attachments.length > 0 || cold.error)) return { threadIdByAgent };
    const there = state.composerDrafts.get(`thread:${threadId}`);
    if (there && (there.text || there.attachments.length > 0)) return { threadIdByAgent };
    const composerDrafts = new Map(state.composerDrafts);
    composerDrafts.set(`agent:${agentId}`, { text: '', attachments: [], pendingUploads: cold.pendingUploads, error: null });
    composerDrafts.set(`thread:${threadId}`, { ...cold, pendingUploads: there?.pendingUploads ?? 0 });
    return { threadIdByAgent, composerDrafts };
  }),
>>>>>>> REPLACE
```

## 4. Tests

**TP** = `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135.test.tsx`; **TF9** = `ProfileChatTab.crewScope.f9.test.tsx` and **T1088** = `ProfileChatTab.bf1088.test.tsx`, both beside it; **TV** = `ui/src/__tests__/ProfileChatTabVoice.test.tsx`; **TS** = `ui/src/__tests__/useStore.chatThreads.test.ts`.

| Case | Runs | What it sees on the tree before its change |
|---|---|---|
| F-1 | 6 | no line; `(communication error)` or `(no response)` in the buffer |
| F-2 | 2 | no line; an agent row in the buffer |
| F-3 | 2 | no line; an agent row in the buffer |
| F-4 | 2 | no line; `(communication error)` after the reply |
| F-5 | 1 | **passes** (a guard: the agent did answer) |
| F-6 (the seam) | 1 | no line on return |
| V-O3, the Voice case (ported) | 2 | `(no response)`; `(communication error)` |
| H-1 (the seam) | 6 | no draft |
| H-2 | 1 | the composer is empty on return |
| H-3, H-4 | 2 | no line |
| H-5 | 2 | the composer is empty |
| H-6 | 1 | `two` is posted to the other chat |
| H-7 | 1 | both are posted |
| H-8 | 1 | the composer is enabled while the second send waits |
| H-9 | 1 | the held word is gone |
| H-10 | 1 | the text lands in the other chat's draft |
| H-11 | 1 | `two` is posted to the chat he opened |
| H-12 | 1 | **passes** (a guard: sent words do not come back) |
| X3, X4 (ported) | 2 | no draft |
| S-1 | 1 | no draft under the thread |
| S-2 | 1 | **passes** (a guard: neither a draft with text nor one with attachments only is overwritten) |

"Another tab plays the call" also ends the arm. It is not driven here, because it runs the same effect cleanup.

### BF-1137 test blocks

**TA-1** (TP)

```
<<<<<<< SEARCH
type Answer = { status: number; body: JsonValue };
=======
/** A string body is an answer that is not JSON. */
type Answer = { status: number; body: JsonValue | string };
/** `'no answer'` is a request that fails: the vessel is stopped, or the connection breaks. */
type Reply = Answer | 'no answer';
>>>>>>> REPLACE
```

**TA-2** (TP)

```
<<<<<<< SEARCH
let chatAnswers: Array<Answer | Promise<Answer>>;
let roomAnswer: Answer;
=======
let chatAnswers: Array<Reply | Promise<Reply>>;
/** The room route's answers, in order; when it is empty the route answers `roomAnswer`. */
let roomAnswers: Array<Reply | Promise<Reply>>;
let roomAnswer: Answer;
/** The mounted tab. */
let view: ReturnType<typeof render>;
>>>>>>> REPLACE
```

**TA-3** (TP)

```
<<<<<<< SEARCH
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}
=======
  const serialised = typeof body === 'string' ? body : JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => JSON.parse(serialised) as unknown,
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

async function respond(pending: Reply | Promise<Reply>): Promise<Response> {
  const reply = await pending;
  if (reply === 'no answer') throw new TypeError('Failed to fetch');
  return toResponse(reply);
}
>>>>>>> REPLACE
```

**TA-4** (TP)

```
<<<<<<< SEARCH
    if (url === `/api/threads/${ROOM}/messages` && method === 'POST') return toResponse(roomAnswer);
    if (url === CHAT_URL && method === 'POST') return toResponse(await (chatAnswers.shift() ?? ok({ response: 'Answer.' })));
=======
    if (url === `/api/threads/${ROOM}/messages` && method === 'POST') return respond(roomAnswers.shift() ?? roomAnswer);
    if (url === CHAT_URL && method === 'POST') return respond(chatAnswers.shift() ?? ok({ response: 'Answer.' }));
>>>>>>> REPLACE
```

**TA-5** (TP)

```
<<<<<<< SEARCH
  let view!: ReturnType<typeof render>;
  await act(async () => { view = render(tab(openThread)); await flush(); });
=======
  await act(async () => { view = render(tab(openThread)); await flush(); });
>>>>>>> REPLACE
```

**TA-6** (TP)

```
<<<<<<< SEARCH
async function settle(pending: Deferred<Answer>, answer: Answer): Promise<void> {
=======
async function settle<T>(pending: Deferred<T>, answer: NoInfer<T>): Promise<void> {
>>>>>>> REPLACE
```

**TA-7** (TP)

```
<<<<<<< SEARCH
  chatAnswers = [];
=======
  chatAnswers = [];
  roomAnswers = [];
>>>>>>> REPLACE
```

**TA-8** (TP)

```
<<<<<<< SEARCH
async function pressEnter(): Promise<void> {
  await act(async () => { fireEvent.keyDown(composer(), { key: 'Enter' }); await flush(); });
}
=======
async function pressEnter(): Promise<void> {
  await act(async () => { fireEvent.keyDown(composer(), { key: 'Enter' }); await flush(); });
}

/** One turn: said into the open mic, or typed and sent with Enter. */
async function send(text: string, spoken: boolean): Promise<void> {
  if (spoken) {
    await captainSays(text);
    return;
  }
  type(text);
  await pressEnter();
}

/** The line above the composer that reads `text`, or null. */
const redLine = (text: string): string | null => screen.queryByText(text)?.textContent ?? null;

/** Shows another crew member in the same tab, as picking one in the full HXI does. */
async function showCrew(agentId: string, threadId: string | null): Promise<void> {
  await act(async () => {
    useStore.setState({ activeProfileAgent: agentId, activeProfileThreadId: threadId });
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await flush();
  });
}
>>>>>>> REPLACE
```

**TA-9** (TP)

```
<<<<<<< SEARCH
    // The second answer carries the new profile: the premise that the tab did load it.
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[1]]))
      .toEqual([['First answer.', undefined], ['Answer.', voiceProfile]]);
  });
});
=======
    // The second answer carries the new profile: the premise that the tab did load it.
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[1]]))
      .toEqual([['First answer.', undefined], ['Answer.', voiceProfile]]);
  });
});

const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const NOT_HANDLED = 'The vessel answered, but this page failed to handle the reply.';
const STOPPED = 'Not delivered: this agent is stopped by the Captain\'s order. Nothing was started.';

describe('BF-1137 a message the vessel did not answer says so', () => {
  it.each([
    ['typed, no answer', false, OPEN, 'no answer', NO_ANSWER],
    ['spoken, no answer', true, OPEN, 'no answer', NO_ANSWER],
    ['typed, no answer, in a chat with no thread yet', false, null, 'no answer', NO_ANSWER],
    ['spoken, an error that is not JSON', true, OPEN, { status: 500, body: 'Internal Server Error' },
      'The vessel answered with an error (status 500). Your message may not have been handled.'],
    ['typed, an error with a reason', false, OPEN, { status: 503, body: { detail: 'Runtime not ready' } },
      'The vessel answered with an error (status 503): Runtime not ready'],
    ['typed, a stopped crew member', false, null,
      { status: 409, body: { detail: { code: 'agent_stopped', message: STOPPED } } },
      `The vessel answered with an error (status 409): ${STOPPED}`],
  ] as Array<[string, boolean, string | null, Reply, string]>)('F-1 a 1:1 message that got no reply is named above the composer and stays his only row [%s]', async (_kind, spoken, openThread, reply, line) => {
    chatAnswers = [reply];
    await mount(openThread, { tts: true });
    await send('Report.', spoken);

    expect(said()).toEqual(['Report.']);
    expect(redLine(line)).toBe(line);
    expect(screen.getByText(line)).toHaveStyle({ maxHeight: '96px', overflowY: 'auto', overflowWrap: 'anywhere' });
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    if (openThread !== null) expect(rows(openThread)).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(composer().value).toBe('');
    expect(composer().disabled).toBe(false);
    expect(noticeText()).toBeNull();
    expect(mocks.speakResponse).not.toHaveBeenCalled();
    if (spoken) expect(getConversationState()).toBe('silence_pending');
  });

  it.each([['typed', false], ['spoken', true]] as Array<[string, boolean]>)(
    'F-2 a room message with no answer is named, stays in the room and is not put back [%s]',
    async (_kind, spoken) => {
      roomAnswers = ['no answer'];
      await mount(ROOM);
      await send('Crew report', spoken);

      expect(roomPosts()).toHaveLength(1);
      expect(redLine(NO_ANSWER)).toBe(NO_ANSWER);
      expect(rows(ROOM)).toEqual([{ role: 'user', text: 'Crew report' }]);
      expect(conversation()).toEqual([]);
      expect(composer().value).toBe('');
      expect(composer().disabled).toBe(false);
    },
  );

  it.each([['a 1:1 chat', OPEN], ['a room', ROOM]] as Array<[string, string]>)(
    'F-3 an answer this page cannot read is not called silence [%s]',
    async (_kind, openThread) => {
      const unreadable: Answer = { status: 200, body: '<!doctype html>' };
      chatAnswers = [unreadable];
      roomAnswers = [unreadable];
      await mount(openThread);
      await send('Report.', false);

      expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
      expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
      expect(rows(openThread)).toEqual([{ role: 'user', text: 'Report.' }]);
    },
  );

  it.each([['a chat with a thread', OPEN, OPEN], ['a chat that had none', null, 'dm-new']] as Array<[string, string | null, string]>)(
    'F-4 a fault after the reply is shown keeps the reply and says what failed [%s]',
    async (_kind, openThread, answeredIn) => {
      mocks.speakResponse.mockImplementationOnce(() => { throw new Error('speech failed'); });
      chatAnswers = [ok({ response: 'Noted.', thread_id: answeredIn })];
      await mount(openThread, { tts: true });
      await send('Report.', false);

      expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
      expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: 'Noted.' }]);
      expect(draftOf(answeredIn)?.error).toBe(NOT_HANDLED);
      expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
    },
  );

  it('F-5 an answer with no text is still the agent\'s empty reply, with no line', async () => {
    chatAnswers = [ok({ response: '', thread_id: OPEN })];
    await mount(OPEN);
    await send('Report.', false);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: '(no response)' }]);
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });

  it('F-6 the line waits in the chat it belongs to, and the next send there takes it down', async () => {
    const first = deferred<Reply>();
    const second = deferred<Reply>();
    chatAnswers = [first.promise, second.promise];
    await mount(OPEN);
    await send('Report.', false);
    await showCrew(PEER_ID, null);
    await settle(first, 'no answer');
    expect(redLine(NO_ANSWER)).toBeNull();

    await showCrew(AGENT_ID, OPEN);
    expect(redLine(NO_ANSWER)).toBe(NO_ANSWER);
    await send('Again.', false);
    expect(said()).toEqual(['Report.', 'Again.']);
    expect(redLine(NO_ANSWER)).toBeNull();
    await settle(second, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(redLine(NO_ANSWER)).toBeNull();
  });
});
>>>>>>> REPLACE
```

**TA-10** (TF9)

```
<<<<<<< SEARCH
  // V-O3: any other non-OK answer reads as it does for a typed send (BF-1135; before, the controller dropped it unread)
  it('V-O3 an open-mic turn answered 404 adds no notice, shows a reply line as a typed send does and the mic keeps hearing', async () => {
=======
  // V-O3: any other non-OK answer is the vessel's error, named above the composer as for a typed send (BF-1137)
  it('V-O3 an open-mic turn answered 404 adds no notice and no agent row, names the error and the mic keeps hearing', async () => {
>>>>>>> REPLACE
```

**TA-11** (TF9)

```
<<<<<<< SEARCH
    expect(conversation()).toEqual([{ role: 'user', text: 'hello' }, { role: 'agent', text: '(no response)' }]);
=======
    expect(screen.queryByText(`The vessel answered with an error (status 404): Agent ${AGENT_ID} not found`)).not.toBeNull();
    expect(conversation()).toEqual([{ role: 'user', text: 'hello' }]);
>>>>>>> REPLACE
```

**TA-12** (TV)

```
<<<<<<< SEARCH
  it("system error placeholders starting with '(' do not trigger TTS", async () => {
    useStore.setState({ voiceEnabled: true });
    // Force the chat POST to reject so handleSend lands '(communication error)'.
=======
  it('a send with no answer is named above the composer, adds no agent row and is not spoken', async () => {
    useStore.setState({ voiceEnabled: true });
    // The chat POST fails, as it does when the vessel is stopped.
>>>>>>> REPLACE
```

**TA-13** (TV)

```
<<<<<<< SEARCH
    await waitFor(() => {
      const conv = useStore.getState().agentConversations.get('agent-007');
      expect(conv?.messages?.some(m => m.text.includes('communication error'))).toBe(true);
    });
=======
    await screen.findByText('No answer from the vessel. Your message may not have arrived.');
    const messages = useStore.getState().agentConversations.get('agent-007')?.messages ?? [];
    expect(messages.map((m) => [m.role, m.text])).toEqual([['user', 'hello']]);
>>>>>>> REPLACE
```

### BF-1138 test blocks

**TB-1** (TP)

```
<<<<<<< SEARCH
/** Shows another crew member in the same tab, as picking one in the full HXI does. */
=======
/** "one" is sent and unanswered, then "two" is said and held. */
async function holdTwo(
  openThread: string | null, opts: { call?: boolean } = {},
): Promise<{ first: Deferred<Reply>; switchTo: (threadId: string) => Promise<void> }> {
  const first = deferred<Reply>();
  chatAnswers = [first.promise];
  const switchTo = await mount(openThread, opts);
  await captainSays('one');
  await captainSays('two');
  expect(said()).toEqual(['one']);
  expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
  return { first, switchTo };
}

/** Back to press-to-talk, in the microphone's menu. */
async function micOff(): Promise<void> {
  fireEvent.contextMenu(screen.getByRole('button', { name: 'Voice input' }));
  await act(async () => { fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt')); await flush(); });
}

async function setCall(threadId: string, live: boolean): Promise<void> {
  await act(async () => {
    const thread = useStore.getState().chatThreads.get(threadId)!;
    useStore.getState().setChatThread({ ...thread, metadata: { meeting_active: live } });
    await flush();
  });
}

/** Shows another crew member in the same tab, as picking one in the full HXI does. */
>>>>>>> REPLACE
```

**TB-2** (TP)

```
<<<<<<< SEARCH
    await settle(second, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(redLine(NO_ANSWER)).toBeNull();
  });
});
=======
    await settle(second, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(redLine(NO_ANSWER)).toBeNull();
  });
});

const MOVED = 'Not sent: you opened another chat while your words waited. You said: "two"';
const micEnded = (words: string): string => `Not sent: the open mic ended while your words waited. You said: "${words}"`;

describe('BF-1138 words the open mic holds are never lost or sent to the wrong chat', () => {
  it.each([
    ['the mic mode is switched off', false, micOff],
    ['the call ends', true, () => setCall(OPEN, false)],
    ['a call starts', false, () => setCall(OPEN, true)],
    ['call audio is switched off', true, async () => {
      await act(async () => { useStore.setState({ callAudioEnabled: false }); await flush(); });
    }],
    ['he selects another crew member', false, () => showCrew(PEER_ID, null)],
    ['the tab closes', false, async () => { await act(async () => { view.unmount(); await flush(); }); }],
  ] as Array<[string, boolean, () => Promise<void>]>)('H-1 held words go into the empty composer of their chat when the arm ends, and are not sent [%s]', async (_kind, call, end) => {
    const { first } = await holdTwo(OPEN, { call });
    await end();
    expect(heldText()).toBeNull();
    expect(draftOf(OPEN)).toMatchObject({ text: 'two', error: null });

    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(draftOf(OPEN)?.text).toBe('two');
  });

  it('H-2 the words are in the first chat\'s composer when he comes back, and not in the other crew member\'s', async () => {
    await holdTwo(OPEN);
    await showCrew(PEER_ID, null);
    expect(composer().value).toBe('');
    await showCrew(AGENT_ID, OPEN);
    expect(composer().value).toBe('two');
  });

  it('H-3 beside a typed draft the line repeats them and the draft stays', async () => {
    await holdTwo(OPEN);
    type('typed draft');
    await micOff();
    expect(composer().value).toBe('typed draft');
    expect(redLine(micEnded('two'))).toBe(micEnded('two'));
  });

  it('H-4 words from two chats are named in the chat of the last of them', async () => {
    const { switchTo } = await holdTwo(OPEN);
    await switchTo(DEFAULT_THREAD);
    await captainSays('three');
    await micOff();
    expect(redLine(micEnded('two three'))).toBe(micEnded('two three'));
    expect(draftOf(DEFAULT_THREAD)?.text).toBe('');
    expect(draftOf(OPEN)?.text ?? '').toBe('');
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });

  it.each([['before', true], ['after', false]] as Array<[string, boolean]>)(
    'H-5 in a chat with no thread yet they stay in its composer when the arm ends %s the first answer names a thread',
    async (_when, endFirst) => {
      const { first } = await holdTwo(null);
      if (endFirst) {
        await micOff();
        expect(composer().value).toBe('two');
      }
      await settle(first, ok({ response: 'First answer.', thread_id: 'dm-new' }));
      if (!endFirst) await micOff();
      expect(said()).toEqual(['one']);
      expect(composer().value).toBe('two');
      expect(draftOf('dm-new')?.text).toBe('two');
    },
  );

  it('H-6 a handoff between the change of chat and the next render does not post to the new chat', async () => {
    const { first } = await holdTwo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(3000);
    expect(said()).toEqual(['one']);
    // One synchronous act: the timers run before React renders the change.
    act(() => {
      useStore.setState({ activeProfileThreadId: DEFAULT_THREAD });
      vi.advanceTimersByTime(3000);
    });
    await act(async () => { await flush(); });
    expect(heldText()).toBeNull();
    expect(said()).toEqual(['one']);
    expect(noticeText()).toBe(MOVED);
  });

  it('H-7 of two transcripts heard before one render, the second is held and sent as the next turn', async () => {
    const first = deferred<Reply>();
    chatAnswers = [first.promise];
    await mount(OPEN);
    await act(async () => {
      for (const text of ['one', 'two']) {
        for (const listener of [...hardware.transcripts]) listener(text);
      }
      await flush();
    });
    expect(said()).toEqual(['one']);
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
  });

  it('H-8 the end of a room\'s reply reveal does not end the next send', async () => {
    const second = deferred<Reply>();
    roomAnswers = [
      ok({ id: 'room-1', thread_id: ROOM, per_agent_replies: [{ agent_id: PEER_ID, callsign: 'Peer', text: 'All stations ready.' }] }),
      second.promise,
    ];
    await mount(ROOM);
    await send('one', false);
    expect(composer().disabled).toBe(false);
    await send('two', false);
    expect(roomPosts().map((body) => body.body)).toEqual(['one', 'two']);
    expect(composer().disabled).toBe(true);

    await advance(20_000);
    expect(rows(ROOM)).toContainEqual({ role: 'agent', text: 'All stations ready.' });
    expect(composer().disabled).toBe(true);
    await captainSays('three');
    expect(heldText()).toBe('Held until the reply ends, then sent: "three"');
    expect(roomPosts()).toHaveLength(2);

    await settle(second, roomAnswer);
    expect(composer().disabled).toBe(false);
  });

  it('H-9 a typed room message answered with an error is named beside held words that went back', async () => {
    const first = deferred<Reply>();
    roomAnswers = [first.promise];
    await mount(ROOM);
    await send('typed', false);
    await captainSays('one');
    await micOff();
    expect(composer().value).toBe('one');

    await settle(first, { status: 500, body: {} });
    expect(composer().value).toBe('one');
    expect(redLine(`${NOT_SENT} You wrote: "typed"`)).toBe(`${NOT_SENT} You wrote: "typed"`);
  });

  it('H-10 a room message sent before the room is rendered goes back to the room\'s own draft', async () => {
    roomAnswers = [{ status: 500, body: {} }];
    await mount(OPEN);
    await act(async () => {
      useStore.setState({ activeProfileThreadId: ROOM });
      for (const listener of [...hardware.transcripts]) listener('Crew report');
      await flush();
    });
    expect(roomPosts()).toHaveLength(1);
    expect(draftOf(ROOM)?.text).toBe('Crew report');
    expect(draftOf(OPEN)?.text ?? '').toBe('');
  });

  it('H-11 words said before the chat had a thread do not go to another chat he opens', async () => {
    const { first, switchTo } = await holdTwo(null);
    await switchTo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: 'dm-new' }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(noticeText()).toBe(MOVED);
  });

  it('H-12 words that were sent do not come back when the arm ends', async () => {
    const { first } = await holdTwo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    await micOff();
    expect(composer().value).toBe('');
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });
});
>>>>>>> REPLACE
```

**TB-3** (T1088)

```
<<<<<<< SEARCH
    chatDrafts: {},
=======
    chatDrafts: {},
    composerDrafts: new Map(),
>>>>>>> REPLACE
```

**TB-4** (T1088)

```
<<<<<<< SEARCH
  // X3 (section 4): ending the call drops the held speech: its line goes and it is never sent.
  it('ending_the_call_drops_held_speech', async () => {
=======
  // X3 (section 4): ending the call ends the wait: the line goes, the words go back to the composer (BF-1138), and they are never sent.
  it('ending_the_call_gives_held_speech_back', async () => {
>>>>>>> REPLACE
```

**TB-5** (T1088)

```
<<<<<<< SEARCH
    act(() => { setMeeting(thread.id, false); });
    expect(heldLine()).toBeNull();
=======
    act(() => { setMeeting(thread.id, false); });
    expect(heldLine()).toBeNull();
    expect(useStore.getState().composerDrafts.get(`thread:${thread.id}`)?.text).toBe('two');
>>>>>>> REPLACE
```

**TB-6** (T1088)

```
<<<<<<< SEARCH
  // X4 (section 4): a newer arm of the controller takes the call's place: the held speech's line goes and it is never sent.
=======
  // X4 (section 4): a newer arm of the controller takes the call's place: the held speech's line goes, the words go back to the composer (BF-1138), and they are never sent.
>>>>>>> REPLACE
```

**TB-7** (T1088)

```
<<<<<<< SEARCH
    expect(getConversationState()).toBe('listening');
    expect(heldLine()).toBeNull();
=======
    expect(getConversationState()).toBe('listening');
    expect(heldLine()).toBeNull();
    expect(useStore.getState().composerDrafts.get('thread:dm')?.text).toBe('two');
>>>>>>> REPLACE
```

**TB-8** (TS)

```
<<<<<<< SEARCH
  it('does NOT regress agentConversations — adding a thread leaves it untouched', () => {
=======
  it('S-1 the first thread of a chat takes the draft written before it, and a running upload keeps its count', () => {
    const file = { attachment_id: 'a', url: '/a', mime: 'text/plain', sha256: 'a', size_bytes: 1, filename: 'a.txt' };
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', { text: 'draft', attachments: [file], pendingUploads: 1, error: 'line' }]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')).toEqual({ text: 'draft', attachments: [file], pendingUploads: 0, error: 'line' });
    expect(drafts.get('agent:agent-ezri')).toEqual({ text: '', attachments: [], pendingUploads: 1, error: null });
  });

  it('S-2 it overwrites no draft that is there, and a later change of thread moves nothing', () => {
    const file = { attachment_id: 'b', url: '/b', mime: 'text/plain', sha256: 'b', size_bytes: 1, filename: 'b.txt' };
    const draft = (text: string, attachments: Array<typeof file> = []) => ({ text, attachments, pendingUploads: 0, error: null });
    useStore.setState({
      composerDrafts: new Map([
        ['agent:agent-ezri', draft('cold')], ['thread:thread-1', draft('there')],
        ['agent:agent-worf', draft('cold')], ['thread:thread-3', draft('', [file])], // a draft of attachments only
      ]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-2');
    useStore.getState().setThreadForAgent('agent-worf', 'thread-3');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')?.text).toBe('there');
    expect(drafts.get('agent:agent-ezri')?.text).toBe('cold');
    expect(drafts.has('thread:thread-2')).toBe(false);
    expect(drafts.get('thread:thread-3')).toEqual(draft('', [file]));
    expect(drafts.get('agent:agent-worf')?.text).toBe('cold');
  });

  it('does NOT regress agentConversations — adding a thread leaves it untouched', () => {
>>>>>>> REPLACE
```

## 5. Enumeration

All searches at `c65ba64f5`, over `ui/src`.

**The draft's `error`.** Two searches, tests excluded:

- `composerDrafts|updateComposerDraft` returns only PT and ST. In PT, lines 465, 468, 2623 and 2642 write the text, the attachments or the upload count and keep the `error`; 473 and 2138 write it.
- `setAttachError` returns PT, and `WardRoomThreadDetail.tsx:68, 199, 209, 214, 216`. Those five are that component's own `useState`, not a composer draft, and they are out of scope.

What touches a composer draft's `error` today:

| Place | Does | After |
|---|---|---|
| PT:473, called at PT:2620, 2633, 2640, 2667 | writes attachment, upload and screen-share errors | unchanged |
| PT:2638, 2663 | clears after an upload or at the start of a capture | unchanged |
| PT:2154 | clears after an OK room answer | removed; the start of the send clears it |
| PT:2138 | writes after a room answer that is not OK | right chat, right words |
| PT:462, rendered at PT:2898 and 2929 | the only rendered reader | still the only one; PA-11 bounds its box |

What touches it after both changes:

| Does | Where |
|---|---|
| writes a line | the four attachment, upload and screen-share errors; the room's error branch (PB-8 to PB-10); PA-6 and PA-9 (the two catches); PA-8 (a 1:1 answer that is not OK); PB-16 (held words handed back); SB-1 (copies the old draft's line to the thread's draft) |
| clears it | PT:2638 and 2663; PA-3 (the start of a send); SB-1 (on the draft it moved from). A draft that does not exist yet starts with `error: null` (ST:1966-1968) |
| reads it without showing it | PA-3 (is there a line to take down); SB-1 (is there anything to move) |

**`sendingRef`** (`sendingRef`): declared at PT:646, set only at PT:1411, read only at PT:2541. After: set in `sendText` and `endSend`, and read by the guard and `replyActive`.
**`setSending`:** PT:1998, 2187, 2282 and 2464. The last three become `endSend`.

**Ends of the arm**

- In the tab: the effect cleanup (PT:2583) and `disarmConversationMode()` at PT:1980, 2488, 2499 and 2506.
- In the controller: the release timer, a preemption and a newer arm. Each reports `'inactive'`, or reaches the cleanup.
- At PT:1980 the words were already taken by the submit and named in the notice, so they are not handed back as well.

**`setThreadForAgent`** (`setThreadForAgent\(`, tests excluded): PT:1525, 2066, 2349 and 2388, `ThreadSidebar.tsx:693` and `conversationShell.ts:62`.

**Tests**

| Test | Fate | Why |
|---|---|---|
| TF9 V-O3 | ported | it pinned `(no response)` for a 404 |
| TV "system error placeholders" | ported | it pinned the buffer row |
| T1088 X3, X4 | ported | they pinned the drop; they now also pin the return |
| O-1 to O-16 of TP | kept | O-7, O-8, O-11 and O-14 fix the fence, the thread-less chat, the restore and the 180 s bound |
| `crewScope.f264` G1 to G5, `groupsend` (422 and the unreadable 200) | kept | the room's error branch is the same for an empty composer |
| `callStatus.ad1434` P3 to P5 | kept | the tile still says no reply came |
| `bf718`, the line that is not speakable | kept | stored rows can still hold `(communication error)` |
| `voicewave`, `a2ui`, `ad1062`, `ad1075`, `audioControl`, `threadTranscript`, `voice.balancedEnd` | kept | they read PT's source; no line they pin changes (by reading) |

Every mock of a chat POST in the `ProfileChatTab*`, `voiceE2E*` and `AgentProfilePanel*` files that returns a body also sets `ok`. This is by reading.

## 6. Mutation table

29 rows. Each `old` is one line and occurs once in its file at stage `final`, ignoring leading spaces. "(none)" means the line is removed. Killers are by reading. Each named case fails with its row applied; other cases may fail too. A case with several runs is named without a label only when all its runs fail. Report a survivor to the Architect and do not weaken a test. Rows 8 and 9 change the same line, and so do rows 25 and 29.

| Row | BF | File | `old` | `new` | Killed by |
|---|---|---|---|---|---|
| 1 | 1137 | PT | `answered = true; // BF-1137: a fault from here on is this page's` | (none) | F-3 [a room] |
| 2 | 1137 | PT | `answered = true; // BF-1137: a fault from here on is not the vessel's silence` | (none) | F-3 [a 1:1 chat], F-4 (both) |
| 3 | 1137 | PT | `if (useStore.getState().composerDrafts.get(composerOwnerOf(requestAgentId, requestThreadId))?.error) showSendLine(null);` | (none) | F-6 |
| 4 | 1137 | PT | `showSendLine(answered ? ANSWER_NOT_HANDLED : NO_ANSWER); // BF-1137: his message stays in the room` | (none) | F-2, F-3 [a room] |
| 5 | 1137 | PT | `showSendLine(answered ? ANSWER_NOT_HANDLED : NO_ANSWER); // BF-1137: never a row in the agent's name` | (none) | F-1 [typed, no answer], F-1 [spoken, no answer], F-1 [typed, no answer, in a chat with no thread yet], F-3 [a 1:1 chat], F-4 (both), F-6, the Voice case |
| 6 | 1137 | PT | `showSendLine(errorAnswerLine(res.status, data));` | (none) | F-1 [spoken, an error that is not JSON], F-1 [typed, an error with a reason], F-1 [typed, a stopped crew member], V-O3 |
| 7 | 1137 | PT | `const data = res.ok ? await res.json() : await readJson(res); // BF-1137: an error's body may not be JSON` | `const data = await res.json();` | F-1 [spoken, an error that is not JSON] |
| 8 | 1137 | PT | `const words = errorMessage(body) ?? errorCode(body);` | `const words = errorCode(body);` | F-1 [typed, a stopped crew member] |
| 9 | 1137 | PT | `const words = errorMessage(body) ?? errorCode(body);` | `const words = errorMessage(body);` | F-1 [typed, an error with a reason], V-O3 |
| 10 | 1137 | PT | `const known = threadId ?? useStore.getState().threadIdByAgent.get(agentId);` | `const known = threadId;` | F-4 [a chat that had none]; with BF-1138 also H-5 [after] and O-8 |
| 11 | 1138 | PT | `if (sendingRef.current \|\| progressSendRef.current) {` | `if (progressSendRef.current) {` | O-2 (both), O-14 (both) |
| 12 | 1138 | PT | `sendingRef.current = true; // BF-1138: at once, so speech heard before the next render is held` | (none) | O-6, H-7 |
| 13 | 1138 | PT | `sendingRef.current = false;` | (none) | O-6, H-7 |
| 14 | 1138 | PT | `if (crewScopeAttemptRef.current !== crewScopeAttempt) return; // a newer send has begun` | (none) | H-8 |
| 15 | 1138 | PT | `if (heldThreads.some((id) => composerOwnerOf(armAgentId, id) !== openChat)) {` | `if (false) {` | O-7, H-6, H-11 |
| 16 | 1138 | PT | `const openChat = composerOwnerOf(outputPolicyAgentIdRef.current, openThreadNow());` | `const openChat = composerOwnerOf(agentId, transcriptOwnerRef.current.threadId);` | H-6 |
| 17 | 1138 | PT | `heldIn.push(openThreadNow());` | `{ const id = openThreadNow(); if (id !== undefined) heldIn.push(id); }` | H-5, H-11 |
| 18 | 1138 | PT | `const heldThreads = heldIn.splice(0);` | `const heldThreads = [...heldIn];` | H-12 |
| 19 | 1138 | PT | `if (state === 'inactive') returnHeldWords(); // BF-1088, BF-1138: the arm's held line ends with it, the words go back` | (none) | X4 |
| 20 | 1138 | PT | `const oneChat = new Set(owners).size === 1;` | `const oneChat = true;` | H-4 |
| 21 | 1138 | PT | `oneChat && !draft.text` | `oneChat` | H-3 |
| 22 | 1138 | PT | `useStore.getState().updateComposerDraft(owners[owners.length - 1], (draft) => (` | `useStore.getState().updateComposerDraft(owners[0], (draft) => (` | H-4 |
| 23 | 1138 | PT | `state.updateComposerDraft(composerOwnerOf(requestAgentId, groupThreadId), draft => ({` | `state.updateComposerDraft(composerOwner, draft => ({` | H-10 |
| 24 | 1138 | PT | `+ (draft.text && text ? (openMic ? ' You said: "' : ' You wrote: "') + text + '"' : ''),` | `+ (openMic && draft.text ? ' You said: "' + text + '"' : ''),` | H-9 |
| 25 | 1138 | ST | `if (there && (there.text \|\| there.attachments.length > 0)) return { threadIdByAgent };` | (none) | S-2 |
| 26 | 1138 | ST | `const cold = state.threadIdByAgent.has(agentId) ? undefined : state.composerDrafts.get(`` `agent:${agentId}` ``);` | `const cold = state.composerDrafts.get(`` `agent:${agentId}` ``);` | S-2 |
| 27 | 1138 | ST | `composerDrafts.set(`` `thread:${threadId}` ``, { ...cold, pendingUploads: there?.pendingUploads ?? 0 });` | (none) | S-1, H-5 [before] |
| 28 | 1137 | PT | `<span style={{ color: '#ff8080', maxHeight: 96, overflowY: 'auto', overflowWrap: 'anywhere' }}>{attachError}</span>` | `<span style={{ color: '#ff8080' }}>{attachError}</span>` | F-1 (all six) |
| 29 | 1138 | ST | `if (there && (there.text \|\| there.attachments.length > 0)) return { threadIdByAgent };` | `if (there && there.text) return { threadIdByAgent };` | S-2 (the attachments-only draft) |

In rows 11, 25 and 29 `\|` is the table's escape for `|`. In rows 26 and 27 the doubled backticks stand for one backtick in the source.

The cleanup's `returnHeldWords()` (PB-20) has no row. When the arm is disposed normally, the controller's `'inactive'` hands the words back too, so removing either call alone is not seen by H-1. It replaces a line that was there for the coalesced case (BF-918's R21).

The campaign runs once, on the reviewed pair. Record the base tree and the sha256 of PT and ST. If only BF-1137 ships, run rows 1 to 10 and row 28.

## 7. Milestones

Two Builder delegations: M1 with M2, then M3 with M4. About 60 tool calls each are expected; stop and report at 120. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A (7) | TP, TF9, T1088, TV, TS; in `ui/src/components/profile/__tests__/`: `ProfileChatTab.crewScope.f264`, `ProfileChatTab.groupsend` |
| B (6) | in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `callStatus.ad1434`, `bf918`, `bf1027`, `pressStop.bf1025s2a`, `audioControl`, `bf718` |
| C (11) | in `ui/src/__tests__/`: `ProfileChatTab.` `conversationWiring`, `bf290`, `bf292`, `bf293`, `bf294`, `bf300`, `bf301`, `ad826`, `bf1022`, `bf1029`; in `ui/src/components/profile/__tests__/`: `ProfileChatTab.voicewave` |
| D (12) | in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `groupReplyIdentity`, `issue1340.groupUnmount`, `threadTranscript`, `a2ui`, `ad1062`, `ad1075`, `ad1291.e2e`, `bf764`, `preload.bf1029s2`, `callGreeting.bf1023`, `pressLease.bf1107`; `ui/src/audio/__tests__/voice.balancedEnd.test.tsx` |
| E (9) | in `ui/src/__tests__/`: `voiceE2E.smoke`, `voiceE2E.preload.bf1029s2`, `ProfileChatTab.test.tsx`, `ProfileChatTab.screenShare`, `useStore.test.ts`, `MobileShell.conversation.ad1308s3b`, `liveToolProgress.shells`; `ProfileChatTab.crewSession` (in `components/profile/__tests__/`); `ui/src/navigation/__tests__/hostPaths.ad1308s2.test.tsx` |

Each run is guarded: one worker, a 1,024 MB cap and about 290 s. D is the largest by file count. The memory of TV, TS and most of Run E is not measured: take the peaks on the base first, and split a run that nears the cap. `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` and `BridgeFaults.test.tsx` are not run focused.

**Known base counts** (BF-1135's Build notes, this tree's `ui/`; act lines in brackets)

| Run | Counts |
|---|---|
| A | TP 22 (0), TF9 15 (0), T1088 4, `f264` 10 (1), `groupsend` 12 |
| B | `callStatus` 16, `bf918` 11 (22), `bf1027` 23, `pressStop` 49, `audioControl` 46, `bf718` 28 |
| C | `conversationWiring` 7 (4), `bf290` 3 (2), `bf292` 10 (59), `bf293` 4 (8), `bf294` 4, `bf300` 5, `bf301` 24 (3), `ad826` 5 (6), `bf1022` 4, `bf1029` 11, `voicewave` 11 |

The rest are recorded on the base first.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator, before any change: Runs A to E | all pass; tests and `not wrapped in act` lines per file recorded |
| M1 | the Builder reproduces Run A's base, then applies TA-1 to TA-13; Run A | 15 fail: TP 13 (F-1 six, F-2 two, F-3 two, F-4 two, F-6), V-O3, the Voice case. F-5 and all other cases pass |
| M2 | PA-1 to PA-11; Runs A to E; `npx tsc -b` | all pass; TP 36; other files at their base count |
| Review 1, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only) on BF-1137; the orchestrator commits it | |
| M3 | TB-1 to TB-8; Run A | 20 fail: TP 17 (all H runs but H-12), X3, X4, S-1. H-12 and S-2 pass |
| M4 | PB-1 to PB-22 and SB-1; Runs A to E; `npx tsc -b` | all pass; TP 54, TS its base plus 2; other files at their base count |
| Review 2, commit 2 | the same for BF-1138 | |
| Campaign | the orchestrator, section 6 | 29 rows killed |
| M5 | the documents, after merging `origin/main`; commit 3 | ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

**`not wrapped in act` lines.** The design adds no state write to an ordinary send, so no change is expected. That is by reading, and reading was wrong once (`bf292` in BF-1135). At risk are the files that send outside `act`: `bf292`, `bf293`, `ad826`, `bf301`, `conversationWiring`, `bf918`, `f264`, `groupsend` and TV. Where a count differs, run that file three times on each tree and report it. Silence nothing.

**Possible leak between cases.** Words held at the end of a test now stay in `composerDrafts`. If a case outside this contract goes red for that reason, report it; the repair is to clear `composerDrafts` in that file's reset.

## 8. What does not change

- The conversation controller, its states, timers and hold bound.
- A refusal by crew scope or policy, and its notice.
- The notice for words fenced while the mic stays armed, and the one for words at the 180 s bound.
- A room message answered with an error, when the room's composer is empty (H-10's window aside).
- An OK room answer with no `per_agent_replies`: his message, no agent row and no line.
- The call tile's status, the speech claim and the reply's priority.
- How press-to-talk captures and sends. A press-to-talk message that fails gets the line, as a typed one does.
- The vessel's routes and the fields of the request bodies. The `history` of a later 1:1 turn no longer carries a failure as the agent's words, because no such row is written.

## 9. Follow-ups (not here)

- Remote images in chat and Ward Room markdown (P2).
- A Ward Room reply that fails is swallowed (P3).
- Press-to-talk overwrites the composer (P3).
- The red line has no screen-reader role (P4).
- The held line (PT:2875) and the amber notice (PT:2894) have no height bound and do not break a long unbroken word (P4, by reading; as today).
- A New chat with Yeo started while his thread-less chat holds words receives them (P4, rare).
- The controller's unused post, F342, the TTS watchdogs, F350, F360 with F3, F281, and the tile half of F343 stay as filed.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

**BF-1137**

1. A 1:1 send that settles without a reply leaves one of these: a refusal's notice (as today, in the open tab only), the red line, or, for an OK 1:1 answer without text, `(no response)`. A room send that gets no answer, an error or an answer this page cannot handle leaves the red line. An OK room answer with no `per_agent_replies` leaves what it leaves today: his message and no line.
2. No failure notice is an agent row or is spoken. A reply already received when this page fails (F-4) stays, and its speech is not taken back.
3. The line does not claim silence after an answer arrived.
4. The text of a sent message goes back to the composer only for a room message answered with an error.
5. The line goes to the chat of the message, also when he has moved on or the chat had no thread.
6. A send that is answered normally, in a chat that shows no red line, writes no more state than before BF-1137.

**BF-1138**

1. Held words end in one place: posted to the chat they were said in, named in a notice, or handed back to a draft.
2. At the moment of the handoff the fence and `sendText` resolve the same thread.
3. `sendingRef` is true from the start of a send until that send ends, and an older send cannot clear it.
4. A typed draft is never overwritten or extended by held words.
5. Moving a thread-less draft overwrites no text or attachment and loses no running upload's count.
6. The comments say what the code does, with the limits of section 2.

## 11. Tracking

- **Build notes:** append to this prompt.
- **DECISIONS.md:** DC-1 with BF-1137, DC-2 with BF-1138, each with the build's date. If BF-1138 is dropped, leave DC-2 out.

**DC-1** (M5)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1137 -- a message the vessel did not answer says so (2026-12-25, #2034 F276, F343)
- **The rule.** One line above the composer of the chat a message was sent in says when the vessel did not answer, answered a 1:1 message with an error (with the vessel's words), or gave an answer this page failed to handle. His message stays, no failure notice is a row in the agent's name, and a reply already received stays. An OK 1:1 answer with no text, and an OK room answer with no replies, read as before.
- **Why there.** The line lives in that chat's composer draft, so it survives a switch of chat and is never posted back as history.
- **The text is not put back when there was no answer.** The message may have arrived, and a second send would double it. A room message answered with an error still goes back to the composer.
- **Rejected.** Removing his row and restoring the text (F276's filed repair); a transcript row; the crew-scope notice slot.
>>>>>>> REPLACE
```

**DC-2** (M5)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1138 -- held words are never lost or sent to the wrong chat (2026-12-25, #2034)
- **The rule.** Words the open mic holds are posted to the chat they were said in, or handed back to it. When the arm ends they become the text of that chat's empty composer; otherwise a line above it repeats them. They are never added to a typed draft.
- **One reading of the open chat.** The fence resolves the thread from the store when it is needed, as `sendText` does. A chat with no thread is the crew member's 1:1 chat, whatever thread that has by now.
- **A pending send is known at once.** The mark is written when a send starts and ends, not at a render, and a send ends only itself.
- **The first thread of a chat takes the draft written before it.**
- **Rejected.** Appending held words to a draft; keeping the arm alive across a switch of crew member.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1137 and BF-1138 (<date>), #2034 -- a message the vessel did not answer says so, and held words come back to their chat.**` It must not hold the word `open` in its first 120 characters.
  - Reach: ordinary for BF-1137; ordinary for held words at the arm's end, the room's older send and the thread-less draft; rare or injected-only for the fence's window, two transcripts and the room's draft key.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. It regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate. Title: `HXI: a message the vessel did not answer says so, and words the open mic holds come back to their chat`. The title has 102 characters and holds no `AD-` or `BF-` number, no `#` number and no word that closes an issue; the body may name the numbers. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - BF-1137: when the vessel does not answer a chat or room message, or the page cannot handle its answer, a red line above the composer says so. A 1:1 message answered with an error shows the vessel's words there. The text is not put back, because it may have arrived. A room message answered with an error still goes back to the composer.
  - BF-1138: words the mic was holding when it stopped are in the composer of the chat you said them in. If you had typed there, or had spoken in two chats, a red line repeats them.
- `npx tsc -b` and the whole UI suite on the candidate. Against the base: the same 592 files and 34 more tests (7,184 passed becomes 7,218, with 1 skipped, if main adds none).

**Orchestrator, in Chromium, before the pull request.** The lab tree, made equal to the candidate and proved by hash, then the same probe on the base. A stubbed page at 1280 x 800 (`/#desktop`) and 390 x 844 with touch (`/`). Reuse the BF-1135 probe (`bf1135-probe.spec.ts`, a lab file). The probe is reviewed before it runs. Its author adds:

- **A chat abort.** `answerChat` takes one more kind of answer, the object `{ abort: true }`, and resolves the held post with `fixtureAbort('connectionrefused')` from `ui/e2e/_helpers.ts`. It is an object because a string is a reply there.
- **A room abort.** The probe's `roomPost` answers at once with success, and a room post does not enter `world.pending`, so `answerChat` cannot abort it. Add `world.roomAbort`, cleared by `resetWorld` and set by P-3 before the send. `roomPost` records the body first, as now, and then returns `fixtureAbort('connectionrefused')` when the flag is set.
- **The second crew member.** On the phone a crew link reads the crew member's default thread, so P-4 needs Kira's: `POST /api/agent/kira/thread` and that thread's reads.
- **The tree's identity** also takes the digest of `src/store/useStore.ts`.

The isolation records each answer in `deliveries`; an aborted request reads `{ aborted: 'connectionrefused' }` there.

| Row | Do | Candidate must show | Base must show |
|---|---|---|---|
| P-1 | type in the default chat; abort the POST | the no-answer line | no line |
| P-2 | say a turn; answer 503 `{"detail":"Runtime not ready"}` | the error line with status 503 and those words | `(no response)` or nothing |
| P-3 | type in the room; abort the POST | the no-answer line; his message in the room; an empty composer | no line |
| P-4 | say `one`, hold it unanswered, say `two`, show Kira, come back | the composer reads `two`; one POST body in all | an empty composer |
| P-5a | as P-4 with a typed draft of 20 characters and `two` 150 characters long; press-to-talk in the menu instead of Kira | the draft unchanged; the line repeats all 150 characters | no line |
| P-5b | as P-5a with `two` as one unbroken word of 3,000 characters | the draft unchanged; the line holds all 3,000 characters, wraps (`scrollWidth` at most `clientWidth` + 1), is at most 96 px high and scrolls (`scrollHeight` above `clientHeight`) | no line |
| P-6 (control) | type and answer normally | no red line; an empty, enabled composer; one reply | the same |

For P-1, P-2, P-3, P-5a and P-5b at both sizes, once the row's premises hold and the held line has gone (the held line itself does not break a long word, as today):

- The line's box is inside the viewport with a height of at least 10 px.
- The composer's input is inside the viewport and enabled.
- The document is no wider than the viewport.

**Premises first.** Each is a hard check on the recorded request bodies and `deliveries`, before the page is judged:

| Row | Premise |
|---|---|
| P-1 | one chat body, and one delivery of it, aborted |
| P-2 | one chat body, and one delivery of it, with status 503 |
| P-3 | one recorded room body and one aborted delivery of it; no chat body |
| P-4, P-5a, P-5b | one chat body, unanswered, and the held line shows `two` before the arm ends |
| P-6 | one chat body, and one delivery of it, a normal reply |

What an outcome means:

- **A premise fails:** the row says nothing about the product yet. Investigate the fixture and the probe, then run the row again.
- **The premises hold and the candidate shows no line:** the line was not written, or was written under another draft key. Record the store's draft keys and stop.
- **The line or the composer is out of the window, or P-5b's line does not wrap or scroll:** a layout defect. Bring it to the Architect.
- **A second chat body in P-4, P-5a or P-5b after the arm ended:** held words were sent. Stop.
- **P-6 fails on the candidate and passes on the base:** a regression. Stop. If it fails on both trees, investigate the fixture.
- **The base shows a line:** compare the recorded tree digests first, then investigate the fixture.

**The Captain**

1. Stop the vessel and send in a 1:1 chat: your message stays, and a red line says the vessel did not answer.
2. The same in a room.
3. Pick another crew member and come back: the line is still there, and the next message takes it down.
4. With the mic in Conversation mode, speak twice before the answer comes, pick another crew member, then go back to the chat you spoke in: the second sentence is in its composer, not sent.
5. The same with something already typed: your typing stays and a red line repeats what you said.

This stubbed probe does not exercise a real microphone, real speech recognition, or a real vessel failure. The Captain's live checks are not measured in a browser.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 29 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The probe's seven rows (P-1 to P-4, P-5a, P-5b and P-6) pass at both sizes, with their premises.
5. No file outside section 0's list changes.
6. Every departure from a block is in the Build notes with its reason.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1102 and BF-1111 (a refusal is the vessel's answer, not the agent's; extended here to every error answer), BF-1108 (the room's restore; kept), BF-1088 and BF-1135 (held words and their fence; completed here), BF-1120 (what he typed is not lost when a form goes; the same principle).

**External.** Not searched: this joins send paths and drafts that ProbOS already has. A retry button with a send identity was considered and deferred: the 1:1 route has no such identity in its request body, so a retry could double a message.

**Blind spots**

- This page does not tell "never arrived" from "arrived, and the answer was lost": both end in the same `catch`. The text says so.
- The line is quiet: it has no role for a screen reader and no sound. A Captain who is only listening will not notice it.
- Returned words sit in a composer that is disabled until a typed send is answered.

## 15. Verified Against Codebase (2026-12-25, tree `c65ba64f5`)

| Claim | Where |
|---|---|
| imports from `crewScopeFetch`; `errorCode`, `errorMessage` and `readJson` are exported | PT:12; `ui/src/utils/crewScopeFetch.ts:36, 56, 61` |
| the draft key and its readers | PT:458-474 |
| `ComposerDraft` and `updateComposerDraft` | ST:586, 1962 |
| `setThreadForAgent` | ST:2422 |
| `sendingRef`, its effect and its reader | PT:646, 1410-1412, 2541 |
| `crewScopeAttemptRef` | PT:489, 2001, 2327 |
| `claimStartedCall` holds the resolution that `openThreadNow` takes over | PT:1181-1190 |
| the guard, the start of a send and the destination | PT:1975, 1985, 1998 |
| the room POST, its error branch, the early release, its catch | PT:2123, 2131-2151, 2187, 2276-2283 |
| the 1:1 POST, the refusal, the reply, the catch | PT:2319-2330, 2404, 2461-2466 |
| the arm effect, the fence, the held line, the cleanup | PT:2481, 2543-2564, 2574, 2583-2590 |
| the red line | PT:2898-2932 |
| its box does not shrink and has no height bound, and its text does not break a long word | PT:2899-2905, 2930 |
| the same kind of style is pinned with `toHaveStyle` in other cases | `ProfileChatTab.crewSession.test.tsx:430`; `GroupChatHeader.a11y.test.tsx:72` |
| an OK room answer with no `per_agent_replies` adds no agent row and no line | PT:2152-2187, 2263-2274 |
| a 1:1 turn's history is read from the agent's buffer | PT:2010-2018 |
| the abort outcome, and how the isolation records it | `ui/e2e/_helpers.ts:125, 243-247` |
| a crew link on the phone reads the crew member's default thread | `ui/src/navigation/conversationShell.ts:56-63` |
| the controller nulls the text without a report at teardown | `ui/src/audio/conversationController.ts:946` |
| the controller reports null and submits in the same call | the same file, 739-746 |
| the hold's quiet time, its poll and its bound | the same file, 236, 240, 247 |
| 409 for a stopped agent with `detail.message` | `src/probos/routers/agents.py:3081` |

### Absence Verified

- **No other production code writes or shows a composer draft's `error` today.** RUN: Grep `composerDrafts|updateComposerDraft` and `setAttachError` over `ui/src`, tests excluded. FOUND: for the first, PT and ST only; for the second, PT and `WardRoomThreadDetail.tsx:68, 199, 209, 214, 216`, which is that component's own state. Section 5 lists the places, and those that BF-1137 and BF-1138 add. HOLDS.
- **Nothing else sets or reads `sendingRef`.** RUN: Grep `sendingRef` in PT. FOUND: 646, 1411, 2541. HOLDS.
- **No other production code writes `(communication error)`.** RUN: Grep `communication error` over `ui/src`. FOUND: PT:2280 and 2462, a comment at `profileTranscript.ts:301`, and tests. HOLDS.
- **Nothing under `ui/e2e` pins a changed text.** RUN: Grep there for the changed strings. FOUND: only `room-attachments.spec.ts:178`, an upload error with no send after it. HOLDS.
- **Unmerged commits on PT, ST or TV since 2026-12-10.** RUN: `git log --all --not origin/main HEAD --since=2026-12-10` over the three files, then `git branch --list --all --contains` for each result. FOUND: eight commits.
  - `ff204f5f4` is the BF-1135 commit before its amend to `13f3b0087`; their `ui/` trees are equal. The branch `bf1135-pre-amend-75d82da96` holds it.
  - `c75df3391` is a local scratch candidate of BF-1121 to BF-1123, whose own commits are in this tree.
  - `334e33331`, `351cdb187`, `3bf15ab72`, `d597c9d41`, `306646950` and `4bcead248` are local review candidates of AD-1312 slices 1b and 2, marked "never merged". No branch holds these six or `c75df3391`.
  - CONCLUSION, by reading these eight and nothing older: no live branch of other work touches the three files.
- **BF-1137 and BF-1138 are unused in this tree.** RUN: `rg` over DECISIONS, PROGRESS, `docs/` and `prompts/`. FOUND: none. HOLDS for this tree only.
