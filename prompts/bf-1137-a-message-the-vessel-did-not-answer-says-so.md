# BF-1137 and BF-1138 -- a message the vessel did not answer says so; held words are never lost or sent to the wrong chat

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 1, the repair of contract review round 1 (nine findings adopted, one adapted).
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 2, after the review of the BF-1138 candidate (the New-chat Limit corrected, an empty thread id refused, H-13, S-4 and S-5 added). The working files were repaired by REPAIR blocks, recorded in the Build notes; the blocks of sections 3 and 4 are as first applied.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 3, after the delta review of revision 2's repairs (the New-chat Limit and DC-2 restated by the order of the two associations, S-4 extended, S-6 added). Tests and text only.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 4, the round-three brake (continue): the New-chat Limit and DC-2 state the rule for each utterance instead of outcomes by order, S-1 extended, row 38 added. Tests and text only.

**Status:** revision 4, after round 3 of the BF-1138 candidate's review (two P3) and the round-three brake
**Issue:** #2034 (stays open)
**Depends on:** BF-1135 (`c65ba64f5`), merged first
**Tests:** 39 new runs, 4 ported cases, none retired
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

- The line is one slot, shared with the attachment errors. A newer line, the next send in that chat, a draft that moves in with the first thread (rule 5), an upload that succeeds or the start of a screen capture replaces or clears it. The next send now also clears an old attachment error in a 1:1 chat. A held word that is only on the line goes with it.
- The attachments of a failed 1:1 send must be attached again.
- His message in a failed send is this page's own row. A reload drops it if the vessel never stored it.
- A request that never settles still shows nothing.
- The line has no screen-reader role, as today.
- A long line wraps, a long unbroken word included, and scrolls within its box, which is at most 96 px high. This is read from the styles. It is not a browser measurement until the probe runs (section 12, P-5b).
- Press-to-talk still overwrites the composer's text, returned words included.
- Words still being transcribed belong to the chat that is open when their text arrives.
- A New chat with Yeo, started from the sidebar around the first answer in Yeo's thread-less chat, makes two writes meet. The sidebar points Yeo at the new chat once the server has created it. The answer points Yeo at the old chat's thread. The order of those writes decides, not the order in which he acted.
  - The typed draft moves once, with the first of the two writes, to the chat that write names (rule 5).
  - Each held utterance belongs to the thread that was open when its text arrived. One that arrived before the chat had a thread belongs to the chat Yeo points at when the words are used. The red line of a message sent without a thread, when no lookup found one, follows the same rule.
  - For those thread-less words the last write so far decides. If it is the old chat's thread (written by the answer, or by the lookup event correlation makes before the send), they belong to the old chat. If it is the New chat, they belong to the new chat. The New chat also stays the last write when the answer writes nothing: the send failed, event correlation is on, or he changed chat while this page was reading the old thread.
  - Words that wait together are judged together. A handoff from the New chat sends them only if every utterance belongs to the New chat. Otherwise none is sent and the amber notice repeats them all (H-13). When the arm ends, rule 4 applies to the same owners.
- A file still uploading when the first thread arrives lands under the old key, as today.
- Two mounts of the tab do not share `sendingRef`.
- If the microphone is preempted twice within one task while an older view stays open, the controller never reports the older arm's end (BF-918's R21). Words that view holds stay on its held line, unsent, until its arm's cleanup hands them back: when the tab closes, or its crew member or mic mode changes. Only an injected fault reaches this.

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
| H-13 | 1 | the composer of the New chat is empty |
| X3, X4 (ported) | 2 | no draft |
| S-1 | 1 | no draft under the thread |
| S-2 | 1 | **passes** (a guard: neither a draft with text nor one with attachments only is overwritten) |
| S-3 | 1 | no draft under the thread |
| S-4 | 1 | the empty id is stored |
| S-5 | 1 | the attachment is not in the thread's draft |
| S-6 | 1 | **passes** (a guard: an empty draft takes down no line that is there) |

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

38 rows. Each `old` is one line and occurs once in its file at stage `final`, ignoring leading spaces. "(none)" means the line is removed. Killers are by reading. Each named case fails with its row applied; other cases may fail too. A case with several runs is named without a label only when all its runs fail. Report a survivor to the Architect and do not weaken a test. Rows 8 and 9 change the same line, and so do rows 25 and 29, rows 27, 32 and 38, rows 30, 31 and 35, and rows 33, 36 and 37. Row 34 is the repair that was rejected for the New chat: in H-13's order it would send the held words there.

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
| 30 | 1138 | ST | `if (!cold \|\| !(cold.text \|\| cold.attachments.length > 0 \|\| cold.error)) return { threadIdByAgent };` | `if (!cold \|\| !(cold.text \|\| cold.attachments.length > 0)) return { threadIdByAgent };` | S-3 |
| 31 | 1138 | ST | `if (!cold \|\| !(cold.text \|\| cold.attachments.length > 0 \|\| cold.error)) return { threadIdByAgent };` | `if (!cold \|\| !(cold.text \|\| cold.error)) return { threadIdByAgent };` | S-5 |
| 32 | 1138 | ST | `composerDrafts.set(`` `thread:${threadId}` ``, { ...cold, pendingUploads: there?.pendingUploads ?? 0 });` | `composerDrafts.set(`` `thread:${threadId}` ``, { ...cold, pendingUploads: 0 });` | S-5 |
| 33 | 1138 | ST | `if (!threadId) return state; // BF-1138 (#2034): an empty id names no thread, so the agent's thread and draft stay` | (none) | S-4 |
| 34 | 1138 | PT | `else useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);` | `else if (useStore.getState().threadIdByAgent.get(requestAgentId) === destinationState.threadIdByAgent.get(requestAgentId)) useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);` | H-13 |
| 35 | 1138 | ST | `if (!cold \|\| !(cold.text \|\| cold.attachments.length > 0 \|\| cold.error)) return { threadIdByAgent };` | `if (!cold) return { threadIdByAgent };` | S-6 |
| 36 | 1138 | ST | `if (!threadId) return state; // BF-1138 (#2034): an empty id names no thread, so the agent's thread and draft stay` | `if (!threadId) return {};` | S-4 |
| 37 | 1138 | ST | `if (!threadId) return state; // BF-1138 (#2034): an empty id names no thread, so the agent's thread and draft stay` | `if (!threadId && !state.threadIdByAgent.has(agentId)) return state;` | S-4 |
| 38 | 1138 | ST | `composerDrafts.set(`` `thread:${threadId}` ``, { ...cold, pendingUploads: there?.pendingUploads ?? 0 });` | `composerDrafts.set(`` `thread:${threadId}` ``, { ...cold, text: there?.text ?? cold.text, pendingUploads: there?.pendingUploads ?? 0 });` | S-1 (the blank draft that is there) |

In rows 11, 25, 29, 30, 31 and 35 `\|` is the table's escape for `|`. In rows 26, 27, 32 and 38 the doubled backticks stand for one backtick in the source.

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
| Repair, before commit 2 | H-13, S-4 and S-5, then Run A; the empty-id guard in ST, then Runs A to E and `npx tsc -b` | first S-4 alone fails; then all pass: Run A 116, TP 55, TS 10 |
| Second repair, before commit 2 | S-4's second half, S-6 and H-13's title; Run A; `npx tsc -b` | all pass, with no red step (guards): Run A 117, TP 55, TS 11 |
| Third repair, before commit 2 | S-1's second half (a blank draft that is there); Run A; `npx tsc -b` | all pass, with no red step (a guard), and the counts do not change: Run A 117, TP 55, TS 11 |
| Campaign | the orchestrator, section 6 | 38 rows killed |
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
- A New chat with Yeo can receive words that were held in his thread-less chat (P4, rare; section 2's Limits say when).
- Two microphone preemptions in one task leave an older, still mounted view's held words on its held line until its arm's cleanup (P3, injected only; `conversationController.ts:878-884`, BF-918's R21).
- An exception between the start of a send and its `try` block leaves the send pending, so later sends are blocked until the tab is remounted (P3, injected only, as before BF-1138).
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

1. Held words end in one place: posted to the chat they were said in, named in a notice, or handed back to a draft. Section 2's Limits name the two exceptions: words said before a chat had a thread, when Yeo points at a New chat at the moment they are used; and two preemptions in one task.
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
- **The first thread of a chat takes the draft written before it.** A New chat started from the sidebar takes it if it is the first thread the crew member is pointed at. Held words do not follow the draft: each utterance belongs to the thread that was open when its text arrived, and one that arrived before the chat had a thread belongs to the chat the crew member points at when the words are used. Words that wait together are sent only if all of them belong to the open chat; otherwise none is sent and a notice repeats them all.
- **Known exceptions.** A New chat can receive words held before the old chat had a thread, if every utterance waiting with them belongs to the New chat by then. Two microphone preemptions in one task can leave an older view's held words on its held line until its arm's cleanup.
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
- `npx tsc -b` and the whole UI suite on the candidate. Against the base: the same 592 files and 39 more tests (7,184 passed becomes 7,223, with 1 skipped, if main adds none).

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
2. All 38 mutation rows are killed.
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

## Build notes

Built on 2026-12-26 (UTC; the host's local date was 2026-12-25 until 07:00Z, and every clock time below is UTC) from the branch `fix/bf-1137-a-message-the-vessel-did-not-answer-says-so-20261226` in the work tree `D:\ProbOS-worktrees\speech-hxi-f149`, from `origin/main` `bf3606390`. Two changes in one contract, for #2034: **BF-1137** (F276 and the transcript half of F343, with the new P2 row for the 1:1 send whose `res.ok` was never checked): a message the vessel did not answer says so; and **BF-1138**: held words are never lost or sent to the wrong chat. Counts are the contract's sections 4, 6 and 7; every figure below is a measurement with its label, and each measurement names its tree or its run.

### What was built

- The contract `prompts/bf-1137-a-message-the-vessel-did-not-answer-says-so.md`, committed in revision 1 as `88ebf0af83edf9dfca6040f966e473eeb193251e` ahead of the code's commits, and revised three times after the reviews of the BF-1138 half (revision 2 after the first, revision 3 after the second and revision 4 at the round-three brake: the New-chat Limit and DC-2 restated, H-13 and S-3 to S-6 added, mutation rows 30 to 38); the copy in the pull request is revision 4. Its blocks, checked by `tools\check_blocks_bf1137.py` against the new base (`--expect m1=13,m2=11,m3=8,m4=23`): 57 blocks in all: M1 13 test blocks (TP 9, TF9 2, TV 2), M2 11 production blocks (PT), M3 8 test blocks (TP 2, T1088 5, TS 1), M4 23 production blocks (PT 22, ST 1), and the two DECISIONS entries DC-1 and DC-2 of the documents step. The Builders applied the 55 blocks of M1 to M4, byte for byte; the other two are the orchestrator's mechanical paste.
- **BF-1137, the change in the contract's words.** When the vessel does not answer a send, answers a 1:1 message with an error, or gives an answer this page fails to handle, one line above the composer, in the `error` slot of the draft of the chat the message was sent in, says so. It reads one of three texts: `No answer from the vessel. Your message may not have arrived.` (the request failed before any answer, in a 1:1 chat or a room); `The vessel answered with an error (status N): <its words>` (a 1:1 answer that is not OK and is no refusal; without words it reads `The vessel answered with an error (status N). Your message may not have been handled.`); and `The vessel answered, but this page failed to handle the reply.` (a fault after an answer arrived). His message stays in the chat. The text is put back into the composer only for a room message answered with an error, as before; after no answer or a 1:1 error answer it is not, because the message may have arrived and a second send would double it. No failure notice is a row in the agent's name and none is spoken; a reply already received stays; an OK 1:1 answer with no text stays `(no response)`, and an OK room answer with no `per_agent_replies` reads as before. The line lives in that chat's draft, so it survives a switch of chat and is never posted back as history; the next send in that chat takes it down when it starts, typed or spoken alike. The red line is bounded at 96 px: it wraps, a long unbroken word included, and scrolls within its box (the attachment error shares the slot and the style).
- **BF-1138, the change in the contract's words.** `sendingRef` is written when a send starts and when it ends, not at a render, and the guard reads it; a send ends only itself (a room send's late `finally` no longer ends his next send). The thread fence names chats by their draft key and reads the store at the moment of use, as `sendText` does; a chat with no thread is the crew member's 1:1 chat, whatever thread that has by now. When the arm ends, held words go back to the chat they were said in, never out: if all of them were said in one chat and its composer has no text, they become its text; otherwise the line in the chat of the last of them repeats them (`Not sent: the open mic ended while your words waited. You said: "..."`); they are never added to a typed draft. The first thread of a chat takes the draft written before it (the store's `setThreadForAgent`), unless that thread's draft has text or attachments. A room message answered with an error goes back to its room's draft, and beside other text the line repeats it.
- **The files.** Two production files: PT `ui/src/components/profile/ProfileChatTab.tsx` (33 blocks: 11 in M2, 22 in M4) and ST `ui/src/store/useStore.ts` (1 block, SB-1, and one line added after the second review: the empty-thread-id guard). Tests: TP `ProfileChatTab.openMicSend.bf1135.test.tsx`, TF9 `ProfileChatTab.crewScope.f9.test.tsx`, TV `ProfileChatTabVoice.test.tsx`, T1088 `ProfileChatTab.bf1088.test.tsx` and TS `useStore.chatThreads.test.ts`. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`, and the conversation controller does not change.
- **Tests.** **39 new test runs**: the contract's 34 (TP +14 for BF-1137 and +18 for BF-1138, TS +2) and five more added after the reviews: S-3 (after the first candidate review), then H-13, S-4 and S-5 (after the second) and S-6 (after the third); **4 ported cases** (V-O3, the Voice case, X3 and X4), none retired. TP goes 22 -> 36 -> 54 -> 55 and TS 5 -> 8 -> 10 -> 11. Two cases were strengthened afterwards without a new run: S-4 (an empty id leaves an existing mapping, the state object and the subscribers alone) and S-1 (a second half: a blank destination draft that is already there must still receive the cold text).
- **The files equal the Architect's, apart from the repairs.** After M2 the four files of the first half equal the Architect's emitted files by sha256 (oracle `hxi\oracle-bf1137-r2\hashes.json`, `stages.m2`); after M4 all seven files equal `stages.m4` except the store test TS, which then held S-3 (ten added lines). The repairs after the second review were applied as the Architect's three REPAIR blocks (see Review): TP gained H-13 (19 lines), TS gained S-4 and S-5 (24 lines) and ST one line, so those three files differ from the oracle by exactly those lines. The repairs after the third review and after the round-three brake were test-only: TS gained 21 more lines (S-4 extended, S-6) and one title line of TP changed (H-13), then 9 lines inside S-1; the production files have not changed since the store guard of the second review. Builders (all `claude-sonnet-5.5`; durations and tool-call counts as the host recorded them): M1 with M2 `5d58d9a3` (878 s, 63 tool calls, no departures, no findings) and M3 with M4 `e838eca1-fa2d-4324-8a6b-951695fde4f2` (763 s, 74 tool calls; its brief added S-3 to the contract's TB-1 to TB-8) and the repair round `42a84f14-3548-4ce1-b6b9-d45fb8f844b7` (544 s, 24 tool calls, no findings), then two edit-only repair rounds that ran no test (the host was left quiet at the other lane's request): `0cc6d2e0-3817-426e-bf26-0d9c5f4e6575` (38 s, 9 tool calls) and `3f3b12d4-1648-432a-b76a-7f7c4d16c053` (32 s, 10 tool calls). The block checker's author is `7d4c0813` (37 tool calls, 1,220 s). The probe author `4b1f1a29` wrote the Chromium probe in the lab tree (`e2e\bf1137-probe.spec.ts`, 1,651 lines, with two config files; copies in `hxi\bf1137-probe\`) and ran nothing; the probe is not a repository file.
- Not changed, as the contract's section 8 lists: the conversation controller, a refusal by crew scope or policy and its notice, the notice for words fenced while the mic stays armed and the one for the 180 s bound, an OK room answer with no replies, the call tile's status, how press-to-talk captures and sends (a press-to-talk message that fails gets the line, as a typed one does), and the vessel's routes and request bodies. The `history` of a later 1:1 turn no longer carries a failure as the agent's words, because no such row is written.

### Red first and the focused sets

Every Vitest run went through the guarded wrapper (one worker, a memory cap and a time limit). **The base** (the new work tree, runs A to E at 03:21 to 03:24Z, all passed, equal to the contract's known counts; `not wrapped in act` lines in brackets): A 78 tests (4), B 173 (22), C 88 (82), D 206 (0), E 160 (25). The files of each run are the contract's section 7 table (A: TP, TF9, T1088, TV, TS, `crewScope.f264`, `groupsend`).

| Step | Result |
|---|---|
| M1 (the 13 test blocks on the base's production code; Run A) | **15 red**, exactly the oracle's: TP 13 (F-1 six, F-2 two, F-3 two, F-4 two, F-6), V-O3, the Voice case. F-5 and every other case pass (F-5 is a guard: the agent did answer). The Builder's Run A on the base had exactly this set |
| M2 (the 11 production blocks of BF-1137; runs A to E) | all green: A 92 (TP 36 after +14), B 173, C 88, D 206, E 160 |
| M3 (the 8 test blocks of BF-1138 on the first half's code; Run A) | **21 red of 113**: the oracle's 20 (TP 17, being all the H runs but H-12; X3; X4; S-1) and S-3. H-12 and S-2 pass on purpose (guards: sent words do not come back; a draft with text or attachments is not overwritten) |
| M4 (the 23 production blocks; runs A to E) | all green: A 113 (TP 54), B 173, C 88, D 206, E 160 |
| Repair (the Architect's three REPAIR blocks after the second review: H-13 in TP, S-4 and S-5 in TS, then the store guard; Run A, then A to E and a run F) | tests alone on the candidate: **1 red of 116**, S-4 (the store kept an empty thread id), with H-13 and S-5 passing as guards; with the guard in ST all green: A 116 (TP 55, TS 10), B 173, C 88, D 206, E 160 and F (seven further files that read or call the changed lines: `ThreadSidebar.newChat`, `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `ProfileChatTab.threadId`, `threadId-prop`, `personality`, `conversationShell.presenter.ad1308s3b`) 38 tests |
| Final files (after the two edit-only repair rounds of the third review and the brake: S-4 extended, S-6, H-13's title and S-1's second half; Run A, 07:00Z) | **117 passed** (TP 55, TF9 15, T1088 4, TV 10, TS 11, `f264` 10, `groupsend` 12), with no red step: the added assertions are guards on the current code, and rows 35 to 38 of the campaign are their proof. Runs B to F were not repeated (nothing they run changed since their last run) |

**The orchestrator's own guarded runs.** After M2 (03:46:50 to 03:49:53Z, peak 512 MB): A 92 passed (4 act lines), B 173 (22), C 88 (82), D 206 (0), E 160 (25); no file differs from its base in tests or act lines except TP (22 -> 36). After M4 (04:28 to 04:32Z, peaks 416 to 479 MB): A 113 (4), B 173 (22), C 88 (82), D 206 (0), E 160 (25). After the repair (05:12 to 05:17Z, peaks 416 to 501 MB): A 116 (4), B 173 (22), C 88 (82), D 206 (0), E 160 (25), and run F passed. **On the final files** (07:00 to 07:01Z, after the two edit-only repair rounds): Run A **117 passed** (TP 55, TF9 15, T1088 4, TV 10, TS 11, `f264` 10, `groupsend` 12; 21.7 s, peak 458 MB), 4 `not wrapped in act` lines (TV 3 and `f264` 1, the base's). Runs B to F were not repeated: no file they run has changed since their last run (no production file changed after the store guard of the first repair), and the whole UI suite ran green on the final files. The Builders' runs all passed as well; the peaks quoted are the orchestrator's. **`not wrapped in act` lines:** no run's count differs from the base's, so the contract's by-reading expectation held this time (4, 22, 82, 0, 25 for A to E).

**The probe on the base** (04:33 to 04:36Z, the lab tree, the unchanged production code): 14 runs, 2 passed (the control, p6) and 12 failed by design; every premise held. The candidate's run is in the Chromium results below.

### Campaign of record

The mutation campaign has 38 rows: the contract's 29, row 30 (SB-1's guard without `|| cold.error`, killed by S-3; added after the first candidate review), rows 31 to 34 (added by the contract's revision 2 after the second review: SB-1's guard without `cold.attachments.length > 0`, `there?.pendingUploads ?? 0` replaced by `0`, the empty-id guard removed, and the direct association write fenced against the mapping at the send's start; killed by S-5, S-5, S-4 and H-13) and rows 35 to 38 (added by revisions 3 and 4 after the third review and the brake: the content guard without its test of the cold draft's content, killed by S-6; the empty-id guard returning a new empty state, and the same guard applied only to a crew member with no mapping, both killed by S-4; and the text transfer lost when a blank destination draft is already there, killed by the second half of S-1). It starts with a baseline run of the five test files (TP, TF9, TV, T1088 and TS), which must pass, and each row counts as killed only when every case its cell names fails (row 10 with the BF-1138 killers too, H-5 [after] and O-8, because the campaign runs on the final tree of the pair). Each row is one guarded run on the reviewed pair, after the whole UI suite because it mutates the production files on disk. The table of the rows is below. **The run of record** ran once, on the final files (the staged tree `f9801205f3c243df5a8ab4870f913bae05027ea5`, then committed unchanged), after the whole UI suite, from 07:01:04Z to 07:09:37Z with one worker through the guarded wrapper: the baseline of the five test files passed **95 of 95**, and **each of the 38 rows was killed by every case its cell names** (39 runs, 0 restore failures, no run not as expected, no file left changed: `git write-tree` read the same before and after; highest peak 507 MB). An earlier run of 34 rows on the tree after the first repair (05:17 to 05:24Z, baseline 94 of 94) also killed every row; the cases of rows 33 and 34 and rows 35 to 38 changed or came later, so this run is the one of record.

| Run | BF | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|---|
| BASE (rows 1 to 38) | none | none (baseline: the five test files of the campaign) | none | 95 passed (95) | none |
| 1 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-3 [a room] | 1 failed, 54 passed (55) | **F-3 [a room]** |
| 2 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-3 [a 1:1 chat], F-4 (both) | 3 failed, 52 passed (55) | **F-3 [a 1:1 chat]**, **F-4** |
| 3 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-6 | 1 failed, 54 passed (55) | **F-6** |
| 4 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-2, F-3 [a room] | 3 failed, 52 passed (55) | **F-2**, **F-3 [a room]** |
| 5 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 [typed, no answer], F-1 [spoken, no answer], F-1 [typed, no answer, in a chat with no thread yet], F-3 [a 1:1 chat], F-4 (both), F-6, the Voice case | 8 failed, 57 passed (65) | **F-1 [spoken, no answer]**, **F-1 [typed, no answer, in a chat with no thread yet]**, **F-1 [typed, no answer]**, **F-3 [a 1:1 chat]**, **F-4**, **F-6**, a |
| 6 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 [spoken, an error that is not JSON], F-1 [typed, an error with a reason], F-1 [typed, a stopped crew member], V-O3 | 4 failed, 66 passed (70) | **F-1 [spoken, an error that is not JSON]**, **F-1 [typed, a stopped crew member]**, **F-1 [typed, an error with a reason]**, **V-O3** |
| 7 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 [spoken, an error that is not JSON] | 1 failed, 54 passed (55) | **F-1 [spoken, an error that is not JSON]** |
| 8 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 [typed, a stopped crew member] | 1 failed, 54 passed (55) | **F-1 [typed, a stopped crew member]** |
| 9 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 [typed, an error with a reason], V-O3 | 2 failed, 68 passed (70) | **F-1 [typed, an error with a reason]**, **V-O3** |
| 10 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-4 [a chat that had none]; with BF-1138 also H-5 [after] and O-8 | 3 failed, 52 passed (55) | **F-4 [a chat that had none]**, **H-5 ends after the first answer**, **O-8** |
| 11 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both), O-14 (both) | 4 failed, 51 passed (55) | **O-14**, **O-2** |
| 12 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | O-6, H-7 | 28 failed, 27 passed (55) | H-1, H-11, H-12, H-13, H-2, H-3, H-4, H-5, H-6, **H-7**, H-8, H-9, O-14, O-16, O-2, **O-6**, O-7, O-8 |
| 13 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | O-6, H-7 | 18 failed, 37 passed (55) | F-6, H-11, H-12, H-13, H-6, **H-7**, H-8, O-1, O-12, O-16, O-2, **O-6**, O-7, O-8, O-9 |
| 14 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-8 | 1 failed, 54 passed (55) | **H-8** |
| 15 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | O-7, H-6, H-11 | 6 failed, 49 passed (55) | **H-11**, H-13, **H-6**, **O-7** |
| 16 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-6 | 1 failed, 54 passed (55) | **H-6** |
| 17 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-5, H-11 | 4 failed, 51 passed (55) | **H-11**, H-13, **H-5** |
| 18 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-12 | 1 failed, 54 passed (55) | **H-12** |
| 19 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | X4 | 1 failed, 3 passed (4) | a_newer_arm_clears_the_held_line |
| 20 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-4 | 1 failed, 54 passed (55) | **H-4** |
| 21 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-3 | 1 failed, 54 passed (55) | **H-3** |
| 22 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-4 | 1 failed, 54 passed (55) | **H-4** |
| 23 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-10 | 1 failed, 54 passed (55) | **H-10** |
| 24 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-9 | 1 failed, 54 passed (55) | **H-9** |
| 25 | BF-1138 | `ui/src/store/useStore.ts` | S-2 | 1 failed, 10 passed (11) | **S-2** |
| 26 | BF-1138 | `ui/src/store/useStore.ts` | S-2 | 1 failed, 10 passed (11) | **S-2** |
| 27 | BF-1138 | `ui/src/store/useStore.ts` | S-1, H-5 [before] | 6 failed, 60 passed (66) | H-13, **H-5 ends before the first answer**, **S-1**, S-3, S-4, S-5 |
| 28 | BF-1137 | `ui/src/components/profile/ProfileChatTab.tsx` | F-1 (all six) | 6 failed, 49 passed (55) | **F-1** |
| 29 | BF-1138 | `ui/src/store/useStore.ts` | S-2 (the attachments-only draft) | 1 failed, 10 passed (11) | **S-2** |
| 30 | BF-1138 | `ui/src/store/useStore.ts` | S-3 | 1 failed, 10 passed (11) | **S-3** |
| 31 | BF-1138 | `ui/src/store/useStore.ts` | S-5 | 1 failed, 10 passed (11) | **S-5** |
| 32 | BF-1138 | `ui/src/store/useStore.ts` | S-5 | 1 failed, 10 passed (11) | **S-5** |
| 33 | BF-1138 | `ui/src/store/useStore.ts` | S-4 | 1 failed, 10 passed (11) | **S-4** |
| 34 | BF-1138 | `ui/src/components/profile/ProfileChatTab.tsx` | H-13 | 1 failed, 54 passed (55) | **H-13** |
| 35 | BF-1138 | `ui/src/store/useStore.ts` | S-6 | 1 failed, 10 passed (11) | **S-6** |
| 36 | BF-1138 | `ui/src/store/useStore.ts` | S-4 | 1 failed, 10 passed (11) | **S-4** |
| 37 | BF-1138 | `ui/src/store/useStore.ts` | S-4 | 1 failed, 10 passed (11) | **S-4** |
| 38 | BF-1138 | `ui/src/store/useStore.ts` | S-1 (the blank draft that is there) | 1 failed, 10 passed (11) | **S-1** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (guarded, `tools\tsc_guarded.ps1`): exit 0 four times, no diagnostic: after M2 in 23.0 s (peak 1,463 MB), after M4 in 23.6 s (peak 1,424 MB), after the first repair in 24.5 s (peak 1,398 MB) and on the final files (the staged tree `f9801205f3c243df5a8ab4870f913bae05027ea5`, 07:00Z) in 22.5 s (peak 1,421 MB).

**The whole UI suite** (`npx vitest run --maxWorkers=1 --shard=i/2`, one worker, through the orchestrator's runner `tools\run_suite_bf1089.ps1`, which also compares the live archive file before and after) on the final files (the staged tree `f9801205f3c243df5a8ab4870f913bae05027ea5`: the second half of the pair staged and the first half committed), run beside the other lane's broad gate with its agreement and its guard watching: shard 1 of 2 (06:08:00Z to 06:21:30Z, 806.9 s, peak 1,357 MB): 296 files, **3,707 tests passed**; shard 2 of 2 (06:21:47Z to 06:33:06Z, 673.9 s, peak 1,488 MB): 296 files, **3,516 tests passed and 1 skipped**. Together **592 test files and 7,223 tests passed with 1 skipped**: the same number of files as the base and 39 more tests than the contract's base figure (7,184 passed and 1 skipped), as the 39 new runs predict. The live archive file was unchanged each time. The same suite on the staged tree before the second review's repairs (04:38 to 05:01Z; the store test then held 8 cases and TP 54 tests) passed the same 592 files with 7,219 tests passed and 1 skipped (+4 with the repairs: H-13, S-4, S-5 and S-6). CI's `ui-tests` job runs the whole suite and the build on the merge ref.

**Chromium, on the base and on the candidate** (Playwright 1.60.0, Chromium 148.0.7778.96; a stubbed page in the lab tree at 1280 x 800 (`/#desktop`) and at 390 x 844 with touch (`/`); the probe is a lab file, `e2e\bf1137-probe.spec.ts` of 1,651 lines with two config files, reviewed in three rounds and not part of the repository). Seven rows at each width: P-1 (a typed message whose POST is aborted), P-2 (a spoken turn answered 503 with a reason), P-3 (a room message whose POST is aborted), P-4 (held words and a second crew member), P-5a and P-5b (press-to-talk beside a typed draft, 150 held characters and one unbroken word of 3,000), and P-6, the control (a normal answer). Each row asserts its premises on the recorded request bodies and deliveries before the page is judged.

- **The base** (the lab's `src` copied from `bf3606390`, 04:33:03 to 04:36:22Z, 199 s, peak 2,275 MB, exit 1 as intended): the control P-6 passes at both widths; the six product rows fail at both widths, and each fails on its product verdicts only, every premise having held: P-1, P-2, P-3, P-5a and P-5b find no red line, P-4's composer does not read `two`, and P-5b's 3,000-character verdicts (it holds them all, wraps, at most 96 px, scrolls) fail for want of a line.
- **The candidate** (the lab's `src` made equal to the work tree's `ui\src` and proved by SHA1 of all 989 files, 05:25:24 to 05:27:14Z, 109 s, peak 2,225 MB, exit 0): **14 of 14 passed**, every verdict held (P-1 7 of 7, P-2 7, P-3 8, P-4 6, P-5a 10, P-5b 14 and P-6 4, at each width), and the hygiene record is empty (no request denied or escaped and no browser error in the 7 tests of each width). The tree identity the probe records equals the staged files: `ProfileChatTab.tsx` `f45ebcdec041...a4f`, `useStore.ts` `2a9793e5e648...87d4` and `conversationController.ts` `6438579c7b82...6071`.
- **Measured on the candidate:** the red line is one element, 366 x 26 px at 1280 and 310 x 26 px at 390 (282 x 26 for the room), above the composer, inside the window, with the composer enabled and empty; with 150 held characters it is 366 x 52 and 310 x 65; with the 3,000-character word it is 96 px high at both widths, wraps (`scrollWidth` equals `clientWidth`) and scrolls (`scrollHeight` 689 and 793 against `clientHeight` 96); the typed draft stays (`my typed draft here!`); in the held-words row one chat body is posted in all and the composer reads `two`; the control shows no line, an empty and enabled composer and one reply.
- **Not exercised:** a real microphone, real speech recognition and a real vessel failure (the page is stubbed), and the Captain's live checks are not measured in a browser. The probe ran on the staged tree of the second review's repair (`2819261acc251bd9e0cb2636f2afc4050fa45faa`); the later repairs changed test files only (S-4 and S-1 extended, S-6 added, H-13's title), so `ProfileChatTab.tsx` and `useStore.ts` are the files it recorded (sha256 equal to the final tree's) and the page it drove is the final one.

### Review

The contract reviews, the probe reviews and the candidate reviews each used a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), read-only; delta rounds continued the first reviewer of their stage.

**Contract round 1:** agent `b459bc71`, 1,469 s: **NOT READY, `Size findings: 0`**, one P2 (the room abort cannot be driven by the probe's harness) and nine P3. **Architect revision 1** (`claude-architect`, exit 0): all ten findings hold (nine adopted, one adapted), 48 patches, each matched once (71,242 -> 80,365 characters). **Contract round 2** (a delta review by the same agent): **READY, no findings, `Size findings: 0`**: all ten findings resolved; it recomputed from the text 34 new runs, 4 ports, TP 22 -> 36 -> 54, expected red 15 and 20, 29 mutation rows, 7 probe rows and the 102-character title, and matched all 57 SEARCH blocks once in memory. It did not check tests, builds, mutations, Chromium or live data.

**The probe, three review rounds** (a fresh `gpt-6.1-sol` Diff Reviewer, `22f0858c`; lab-only, nothing in the repository): **Round 1** (806 s) NOT READY: the no-second-POST observation ended after 3 s, before the controller's 4 s quiet, and the speech was finished only after the verdict (a finding that wastes a run), and four unused helpers (a size finding); repaired by a fresh Builder `4e1c0069` (17 tool calls, reasoning effort high). **Round 2** NOT READY: the speech start must be a hard premise and its end event awaited, and the 150 s per-test limit did not cover the counted allowances (190 s for P-5b); repaired by the same Builder (a hard premise, the delivered end awaited through the harness's `ends` counter, the timeout raised to 300 s). **Round 3** NOT READY: the mobile P-4 row's allowances sum to 319.7 s against the 300 s limit. The orchestrator applied the reviewer's prescribed number, **a per-test timeout of 420 s, without a fourth review round**: only a bound changes (stated under Departures). Final files: spec sha256 `13292011EE96C8295E5E3B52E67AC4BC447F969EB7E921DC6BE1EC6CD68B21EC`, config `D7E998077725DB0A1568E7C20FF62B34E81016BFB953815A517765BD55E91F9D`, vite config `ABE5D10FE6798FF417FF1394BD949C797F249C15700E5AAF7315FB91D8CC5DC9`.

**The review of the BF-1137 half** (the staged tree `54df1f291c4fa12828479a36691497a2504c5e22`, base `88ebf0af8`; agent `6e7d923c-f8dd-43f0-9fb5-62b1c3cec9a1`, 884 s, read-only; record `hxi\review-bf1137-candidate-r1-report.md`): round 1 **NOT READY, `Size findings: 0`**, three findings, verified by reading (it ran no test):

- **F1, P2, ordinary reach, not a regression** (an incomplete repair): a failed send in a chat with no thread yet writes its line under the draft key `agent:<id>`; when that chat later gets its first thread, the store changed only `threadIdByAgent` and the renderer read `thread:<id>`, so the line stayed under the abandoned key and vanished with no documented clearing event. **Closed in this pair by BF-1138's store change** (SB-1 moves the whole draft written before the first thread, its `error` included) and pinned by S-3 (see Departures); the first half was committed as staged, byte-identical to the contract (commit `e03ca8e22d3f71deb5b2e141d6c74a17cb1d050c`, tree `54df1f291c4fa12828479a36691497a2504c5e22`).
- **F2, P2, only when a fault is injected, not a regression:** a valid JSON OK answer whose `response` is truthy and not a string passes into the message stores and throws on a later render, outside the new catch. **Recorded** (Findings recorded).
- **F3, P3, only when a fault is injected, not a regression:** `errorAnswerLine` knows only the shapes `crewScopeFetch.ts` reads; a JSON string or an `{ "error": "..." }` body gets the generic status line. No ordinary producer found. **Recorded.**

`Size findings: 0` for the contract rounds (0 and 0) and for the review of the BF-1137 half. The reviewer's property table: the success paths, chat ownership of the line, the next-send clearing and the error shapes hold by reading except as above; the 15 base failures discriminate; mutation rows 1 to 10 and 28 have killers that discriminate by reading. Not checked by it: tests, build, mutation campaign, whole suite, gate, live requests, layout.

The review of the BF-1138 half (the staged tree `1bfb365a6142eb73210cef80b0a86bef5963270a`, agent `07b4e7fb-182d-457c-ab21-a913c7f9790c`, verifying the whole path of F1 and S-3) and what was repaired after it:

- **Round 1** (staged tree `1bfb365a6142eb73210cef80b0a86bef5963270a`, base `e03ca8e22`; agent `07b4e7fb-182d-457c-ab21-a913c7f9790c`, 1,229 s, read-only; record `hxi\review-bf1138-candidate-r1-report.md`): **NOT READY, `Size findings: 0`**, five findings, by reading. (1) P2, ordinary reach, classed a regression: the documented New-chat Limit fails after a late first answer replaces the sidebar's association of the crew member's thread (`ProfileChatTab.tsx` at the direct association write and after the unheld read), so held words then resolve to the old chat while the draft has moved to the New chat. (2) P2, only when a malformed response is injected, a regression: an empty thread id moved the draft into `thread:`, a key no view reads. (3) P3: two clauses of the store's first-thread move (`cold.attachments.length > 0` and the destination's upload count) survived every case. (4) P3, injected-only: two microphone preemptions in one task leave an older, still mounted view's held words on its held line until its arm's cleanup. (5) P3, injected-only: an exception between the start of a send and its `try` leaves the send pending.
- **The Architect decided** (a read-only consult, `claude-architect` on Opus, 04:56 to 05:00Z, exit 4 with one denied `git grep`; `hxi\architect-bf1138-rev2.out.txt`): finding 1 is confirmed as a false sentence in the Limits (P3), not a code regression: the server files a thread-less send in the agent's default thread, which the answer names, so the words belong to the old chat and the refusal is rule 3 working (H-11 pins it). **Decision: document it and add a guard case, H-13, with no change to `ProfileChatTab.tsx`** (repairing the association writes ranked second, because it would post the old chat's words into the New chat; tagging each held utterance with its send ranked third). Finding 2 confirmed, repaired by `if (!threadId) return state;` as the first line of `setThreadForAgent`, and case S-4; finding 3 confirmed, repaired by case S-5 and mutation rows 31 and 32; findings 4 and 5 confirmed and recorded as follow-ups, finding 4 with a sentence in the Limits. His revision 2 of the contract (18 patches, each applied once) restated the Limits and added H-13, S-4, S-5 and rows 30 to 34. A repair Builder (`42a84f14-3548-4ce1-b6b9-d45fb8f844b7`) applied his three REPAIR blocks: on the tests alone, 1 of 116 failed (S-4), with H-13 and S-5 passing as guards; with the store guard all green (A 116, B 173, C 88, D 206, E 160 and a run of seven further files that read or call the changed lines, 38 tests).
- **Round 2, a delta review** (the same agent, 17 minutes, delta `1bfb365a...` to `2819261acc25...`, 44 added lines; record `hxi\review-bf1138-r2-delta-report.md`): **NOT READY, `Size findings: 0`**, three P3. Findings 2 and 3 of round 1 resolved; findings 4 and 5 correctly deferred. **N1** (ordinary reach, documentation only): the Limit treats an answer as freezing an identity that stays mutable; the real sidebar awaits the thread's creation before it installs the New-chat association, so both orders occur (the New chat first, then the old chat's answer; or the answer first, then the New chat). **N2** (ordinary reach): no case discriminates the empty cold-draft guard against an existing destination that holds only a line. **N3** (injected-only): S-4 does not pin that an empty id leaves an existing mapping, the state object and the subscribers alone.
- **The Architect's revision 3** (a read-only consult, 05:34 to 05:37Z, exit 0; `hxi\architect-bf1138-rev3.out.txt`): all three confirmed. The New-chat Limit and DC-2 are restated by the order of the two association writes, and the behaviour is acceptable in both orders (the words are named and kept, or they go to the chat the mapping names and the Captain has open; they are never lost; this is a disclosed exception, not a regression, because words said before a chat had a thread were not fenced at all before BF-1138). S-4 is extended and S-6 added (guards on the current code; rows 35 to 37 are their proof), H-13's title corrected; 16 patches to the contract, each applied once. A Builder (`0cc6d2e0-3817-426e-bf26-0d9c5f4e6575`, edits only, no test run, because the host was quiet by the other lane's request) applied the three blocks.
- **Round 3, a second delta review** (the same agent, 16 minutes, delta `2819261acc25...` to `f2d85d32986271b977376c4c7e44ff8acc1154be`: the store test TS +21 lines and one title line in TP; record `hxi\review-bf1138-r3-delta-report.md`): **NOT READY, `Size findings: 0`**, two P3, both ordinary reach, neither a regression, the production files unchanged. N1 to N3 resolved. **F1** (documentation only): the New-chat Limit and DC-2 overstate for a mixed list of held words: words said later in the New chat capture the New thread's id, so a held list `[undefined, New]` with Yeo mapped to New resolves to `[New, New]` and passes the fence, while `[undefined, Old]` resolves to `[New, Old]` and the whole joined batch, the earlier words included, is refused. **F2** (a gap in the tests, ordinary inputs): the first-thread move written as `{ ...cold, text: there?.text ?? cold.text, pendingUploads: there?.pendingUploads ?? 0 }` loses non-empty cold text when an existing destination holds empty text, and no case caught it (the positive text-transfer cases have no destination draft, S-5's destination is paired with empty cold text, S-6 returns before the copy).
- **The round-three brake** (a read-only consult of `claude-architect`, 05:57 to 05:59Z, exit 4 with one denied `git write-tree`; `hxi\architect-bf1138-brake3.out.txt`; decision recorded on #2034 as comment `8086097108`): both findings are right, and he found a third wrong clause in the same Limit, the words handed back when the owners of the held words differ. **Decision: continue, one more round, narrow**: the Limits and DC-2 are restated as a rule per held utterance (each belongs to the thread open when its text arrived; words said before the old chat had a thread follow the last association write; words that wait together are judged together); one assertion is added inside S-1, a second half in which a blank destination draft already exists and the cold text must arrive (the proof of the new mutation row 38); the production files and the other tests do not change; if the round leaves only another wording finding or a surviving mutant, a new brake call is needed and he expects to recommend rescoping. 13 patches to the contract, each applied once (revision 4: 38 mutation rows). A Builder (`3f3b12d4-1648-432a-b76a-7f7c4d16c053`, 32 s, 10 tool calls, edits only, no test run) applied the S-1 block: the store test TS +9 lines (the staged tree `f9801205f3c243df5a8ab4870f913bae05027ea5`).
- **Round 4, a third delta review** (the same agent, about 36 minutes; delta `f2d85d32986271b977376c4c7e44ff8acc1154be` to `f9801205f3c243df5a8ab4870f913bae05027ea5`: the store test TS +9 lines inside S-1, no removals; record `hxi\review-bf1138-r4-delta-report.md`): **READY, `Size findings: 0`**, no new finding. F1 and F2 of round 3 are resolved by reading: the restated Limits and DC-2 hold for any list of held owners (checked against `ProfileChatTab.tsx` 465-468, 2574-2580 and 2599-2613, `conversationController.ts` 638-640 and 728-735, and the actual association writes of the sidebar, the lookup and the answer); the second half of S-1 passes on the current code and fails at `TS:100` under mutation row 38; the production files and the other tests did not change (blobs compared). It noted one more unpinned variant, which is not a finding and is not in the staged code: `|| cold.pendingUploads > 0` added to the first-thread move's content predicate is expected, by the reviewer's reading, to survive the named cases (not executed; survival of the whole UI suite not verified; by my reading its only visible effects are a blank `thread:<id>` draft where none existed and, for a destination holding only a red line, the replacement the Limits already name); it is recorded under Findings recorded. The BF-1138 half had four completed rounds in all (the candidate, then three deltas), each `Size findings: 0`; the Architect's round-three brake allowed this one.

### Departures

None from the contract's blocks: the Builders took none, and the changed files equal the Architect's emitted files, except these, which the orchestrator decided and records here:

- **S-3 and mutation row 30 were added by the orchestrator after the first candidate review** (F1). No case pinned the primary case, a draft that holds only the line (a failed send leaves no text), and none of the contract's 29 rows killed the clause `|| cold.error` in SB-1's guard. The contract's revision 2 (the Architect, after the second review) adopted both: its section 4 lists S-3, S-4, S-5 and H-13 and its section 6 has 34 rows. The blocks of its sections 3 and 4 are as first applied: S-3, H-13, S-4, S-5 and the store guard were applied as REPAIR blocks, which this section and the Review record.
- **Two repair rounds were applied without running a test** (the third review's, Builder `0cc6d2e0`, and the brake's, Builder `3f3b12d4`: edits only), because the other lane's broad gate was running and the host was left quiet at its request. What they changed (S-4 extended, S-6, H-13's title and S-1's second half) ran afterwards: the whole UI suite on the final files (7,223 passed, 1 skipped), Run A (117 passed), `tsc -b` and the 38-row campaign.
- **The probe's last repair was applied without a fourth review round**: the per-test timeout from 300 to 420 s (round 3's prescribed number). The orchestrator judged it a mechanical repair of a bound; the brake of three rounds concerns a candidate under review, but the repair is stated here. The probe is a lab file and is not in the pull request.
- **One wording slip in the contract's table**, not a block defect: rows 26 and 27 of section 6 read "a doubled backtick" for one backtick of the source (the checker read it as one). The contract's "TS its base plus 2" and its 20 red at M3 are, with S-3, "plus 3" and 21.
- The contract's block counts hold (13, 11, 8 and 23 blocks; 29 of 29 mutation rows had their `old` text once at M4, each as a whole line); TB-8, DC-1 and DC-2 hold two em dashes each in the contract, which the Builders kept byte for byte.

### Findings recorded

**Already on #2034** (comment `8083304489`, filed 2026-12-26 at 03:16Z, after this contract was drafted and before it was built; the issue was dumped again at 08:29Z on 2026-12-26 and this comment read in full): F364 to F367 are the rows this pair repairs (F364: a send whose request fails shows no error in a chat that has a thread, and a non-OK answer reads as the agent's words, the 1:1 send whose `res.ok` was never checked; F365: the thread fence reads the last render; F366: held words dropped without a sign when the arm ends; F367: two transcripts before one render both posted); F368 is the controller's unused post; F369 the TTS watchdogs; F370 remote images in chat and Ward Room markdown (P2); F371 press-to-talk overwrites the composer (P3); F372 the red line has no screen-reader role (P4); F373 a New chat with Yeo (P4, rare); and, under F278 and F279, a Ward Room reply that fails is swallowed (P3). So the contract's section 9 rows for those are filed already and are not filed again. Two older rows are where two of this pair's follow-ups go (found by the duplicate search of the documents audit): **F345** (P4, injected-only; comment `8057756894`, 2026-12-25: a store publication that throws at the start of `sendText` leaves the composer pending, because `setSending(true)` runs before the `try` whose `finally` resets it) and **F287** (P3, cosmetic; comment `7978450365`: the policy notice above the composer does not wrap a reason token wider than the slot, no `overflowWrap`).

**To be filed on #2034 after the merge**, as new rows (F2 and F3 of the first candidate review, F4 of the second and the surviving variant) or as additions to the rows each item names (F5 under F345, the held line under F287, the amendments of F371 to F373), numbers assigned then to the new rows (the orchestrator checks #2034 for duplicates before filing; no new issue). Anchors are by file and function; the line numbers the reviewer gave are of the staged first-half tree and may have moved.

- **F2 of the first candidate review** (P2, only when a fault is injected, pre-existing): a valid JSON OK answer whose `response` is truthy and not a string is stored as the agent's words and throws on a later render (`.trim()` in `profileTranscript.ts` and `.split()` in `ProfileChatTab.tsx`, outside the new catch; the reply pipeline renders a string). Repair with the next change to the send path: check the reply-text type in `ProfileChatTab.tsx`'s send, before the store writes in `useStore.ts`.
- **F3 of the first candidate review** (P3, only when a fault is injected): the `errorAnswerLine` helper in `ProfileChatTab.tsx` reads only `errorMessage(body) ?? errorCode(body)` from `crewScopeFetch.ts` (FastAPI's `detail` wrapper); a parsed JSON string or `{ "error": "..." }` gets the generic status line. Repair: a local string and `error`-string fallback.
- **The contract's section 9 row that is partly on #2034 already:** the held line and the amber notice have no height bound and do not break a long unbroken word (P4, by reading; as today). F287 files the policy notice's missing `overflowWrap` (the amber slot also carries the held-word notices), so this goes in as an **addition under F287**: the amber notice has no height bound, and the held line has neither a bound nor a wrap.
- **Stay as filed:** F342, F350, F360 with F3, F281, the tile half of F343, F368, F369, F370 and the addition under F278 and F279.
- **To be marked repaired after the merge, where the rows stand on #2034** (the orchestrator checks the issue before it marks): F364, F365, F366 and F367, with F276 and the transcript half of F343 (BF-1137). **To be amended there:** F371 (press-to-talk also overwrites the words BF-1138 handed back), F372 (the failed-send line of BF-1137 uses the same slot and has no role either) and F373 (below).
- The follow-ups the reviews of the second half add:

- **F4 of the second candidate review** (P3, only when a fault is injected, not a regression): two microphone preemptions in one task leave an older, still mounted view's held words on its held line until its arm's cleanup (the tab closes, or its crew member or mic mode changes), because the controller replaces the pending inactive notification (`conversationController.ts`, the coalescing BF-918 records as R21). The repair is a non-coalesced per-arm retirement notification, a controller change outside this contract's scope; until then the contract's Limits name the exception.
- **F5 of the second candidate review, an addition under F345** (the review rated it P3, only when a fault is injected, as before BF-1138; F345 is filed P4): F345 (comment `8057756894`) files a store publication that throws at the start of `sendText`, before the `try` whose `finally` resets `sending`; the review found that the same gap also covers an exception between the start of a send (`ProfileChatTab.tsx`, where `sendingRef` becomes true) and that `try`, in the attachment handling or the optimistic room insertion: it leaves the send pending, so later sends are blocked until the tab is remounted. An outer `finally` around the accepted send's initialization would cover both, keeping the room's early release.
- **A surviving variant of the first-thread move, noted by the fourth review** (P4, a mutant only; the reviewer did not call it a finding and the staged code does not contain it): adding `|| cold.pendingUploads > 0` to the cold-content predicate in `setThreadForAgent` (`useStore.ts`) is expected, by the reviewer's reading of the named cases, to survive them (it was not executed, and survival of the whole UI suite is not verified), because no case supplies an upload-only cold draft with empty text, attachments and line. By reading it creates a blank `thread:<id>` draft where none existed, and replaces a destination's lone red line (the blank-destination case the Limits name). Pin it, if ever wanted, with one case in `useStore.chatThreads.test.ts` and a mutation row.
- **Proposed amendment to F373 after the merge** (the row for a New chat started from the sidebar around the first answer of Yeo's thread-less chat): the draft moves with the first of the two writes (the sidebar's, once the server has created the thread, and the answer's); each held utterance belongs to the thread that was open when its text arrived, and one said before the old chat had a thread belongs to the chat Yeo points at when the words are used, so for those the last of the two writes decides; words that wait together are judged together, so a handoff from the New chat sends them only if every utterance belongs to the New chat, and otherwise none is sent and the amber notice repeats them all (the contract's Limits). It stays open as a P4: a report of it in real use would be the reason to tag each held utterance with the send it waited on.
