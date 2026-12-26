# BF-1135: the 1:1 chat's open mic sends each spoken turn through the composer's own send path

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 -- revision 1, the repair of contract review round 1 (8 findings adopted, 3 adapted). Revisions 2 and 3 are text repairs that the reviewers prescribed (contract review round 2: R2-1 to R2-4; the built candidate's review: F1 to F3, with six test blocks that delete the unused mock lines), applied by the orchestrator. Revision 4 changes this header only.

- **Status:** revision 4, built; the candidate review returned READY in round 2 (the Build notes at the end of this file give the runs and the reviews). R2-4 is recorded, not repaired (section 9)
- **Dependencies:** the #1990 batch (BF-1133, BF-1134) merged first. No overlap with this batch's production or test files. Its tracker entries are the newest, so this batch's go above them
- **Anchored on:** #2034 (F286, F269, F282, F283, F270, F285). #2034 stays open
- **Estimated tests:** 23 new test runs; 24 runs retired with their reasons; net -1 run. One test file added, one deleted
- **Save as:** `prompts/bf-1135-the-chat-open-mic-sends-through-the-composer.md`

## 0. Scope

| Key | File | Blocks |
|---|---|---|
| PT | `ui/src/components/profile/ProfileChatTab.tsx` | PT-E1 to PT-E26 |
| CC | `ui/src/audio/conversationController.ts` | CC-E1 to CC-E8 |

UI and documentation only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`. No page of `docs/architecture/` describes the chat's open mic, so none changes.

## 1. Problem

Outside a call, conversation mode has its own send path in the conversation controller (`conversationController.ts:672-710`), beside the composer's `sendText`. The two have drifted apart:

- **F286.** The controller posts each history row under `content` (`ProfileChatTab.tsx:2621-2627`). The vessel reads `text` (`cognitive_agent.py:11384`), so every row reaches the prompt blank. The Captain's own spoken turns are not in the history at all: the arm stores only the reply (`:2649`). Each transcript also overwrites what he was typing (`:2629`).
- **F269.** The post names no thread (`conversationController.ts:673`), so the vessel answers in the agent's default thread (`agents.py:3117`). In another thread he sees neither his words nor the reply. In a group room without a call, his speech goes to the host's 1:1 chat.
- **F282.** A policy refusal (`403 intent_denied`) is dropped without a word.
- **F283.** A vessel note (`system: true`) is stored, and may be spoken, as the agent's words.
- **F270.** A second utterance is posted while the first is unanswered.
- **F285.** The call arm builds a history that nothing reads (`:2535-2542`).

`sendText` already does each of these correctly, and the call arm already sends through it.

## 2. Solution

1. The tab makes **one arm** for the 1:1 chat and the call. Its `submitTranscript` calls `sendText(text, true, true)`. The third argument, `openMic`, marks a turn the open mic heard.
2. **Draft and attachments.** An open-mic turn does not send or clear the composer's text or its attachments. It is posted with `attachment_ids: []`. This holds in calls too. It looks at the draft in one place only: after a failed room post (rule 10) it checks whether the draft is empty, and leaves the draft's attachments where they are.
3. **The composer stays usable** while an open-mic turn waits for its answer. Enter does nothing until then, and the text stays. A typed turn still disables the composer, as today.
4. **Overlap.** Words heard while a turn is unanswered are held, shown and sent as the next turn (BF-1088's rule, now also outside a call).
5. **Held words belong to the thread they were said in.** The controller joins all he says while he waits into one text. It is sent only if every part of it was said in the thread that is open when it is sent. Otherwise none of it is sent: the notice above the composer says so and repeats all of it, and the mic stays armed. The comparison is made as of the tab's last render (Limits). Words said in a chat that had no thread yet go to the thread open when they are sent.
6. **Group rooms.** Outside a call, speech goes to the room, as typing does. The replies stay text.
7. **Echo gate and barge-in** are the call's. A fresh transcript is dropped when the arm's `canListen` gate is closed. That gate reads the meeting's reported-speaker ref and the tab's own-TTS ref, including unnamed speech, with F342's limitations. When its enabled detector fires, the tab calls the speech-stop path; the 1:1 chat's episode logs `path=chat`. With barge-in off the detector is not enabled, and words said during the reply are still dropped. The unchanged TTS watchdogs clear the own-TTS signal after 45 s without an expected length (including browser speech), after at most 5 min for server speech, or after a 5 s sentence gap. This can reopen the mic only when the meeting-wide speaker gate is also open. Audio still playing can then be transcribed as his words. Previously accepted held words are not gated again at handoff and follow rule 9.
8. **Priority.** The reply to an open-mic turn sent outside a call is spoken as `'interactive'`. A turn sent in a call keeps its rule: `'interactive'` if the call is live when the answer comes, else `'narration'`. The reply also carries the answer's emotion, which the controller's path did not.
9. **Release.** A release period starts after a transcript handoff, or when holding first moves the controller to `silence_pending`. The timer trusts a pending answer or speech for at most 180 s from that start; an echo refresh preserves that bound. Held words are handed over at the first one-second look after the shorter of 4 s and the release time since the quiet clock last reset (a period start, a pending look, a held utterance or an echo refresh). With the usual release time and no later activity, this is about 183 s; later activity can delay it. The thread fence runs first (rule 5): a mismatch names the words, keeps the mic armed and starts another release period without posting. Otherwise, a send still pending makes `sendText` name the words and release the mic; with no send pending it posts them and starts another release period. Words first handed over after the bound follow the same fence and send guard.
10. **A failed room post.** When the vessel answers with a status that is not OK, his words go into an empty composer, as for a typed send; beside a typed draft, the error line repeats them. When the request itself fails and no answer comes, nothing is restored, as for a typed send today: his words stay as his row in the room.
11. The set of utterances in flight (`speechInFlightRef`) had one reader, the removed chat arm, so it is removed.

**What changes in calls.** Today the next spoken turn clears the composer and takes a file attached there. After this change both wait for Send. Section 8 lists every change in calls, with the case that proves it.

**What changes at rest.** Nothing: with no open mic armed, no text, timer or request differs.

**Limits**

- A reply that the socket delivers before the HTTP answer is spoken by the transcript effect, as `'narration'`, as in a call.
- Words said after an answer arrives and before its first sound are a new turn, as in a call. The gate closes when speech starts.
- Held words go after at least 4 s of quiet (or the release time, if shorter), at a look that runs once a second.
- Two transcripts delivered before the page renders once can both be posted.
- Words still being transcribed when he switches threads go to the thread open when the text arrives.
- The thread fence compares the open thread as of the tab's last render, while `sendText` resolves the destination from the store when it runs. A handoff that falls between a store change of the open thread and the render after it passes the fence and posts to the new thread (reach: injected-only; section 9).
- Selecting another crew member, leaving conversation mode or anything else that ends the arm drops held words without a notice.
- While a turn to one member is unanswered, words to another member are held, as typing to that member is blocked.
- With no held words and no further activity, a send still pending past 180 s plus the release time finds the mic released. With held words, the thread fence may name them and leave the mic armed; otherwise the pending-send guard releases it only if the send is still pending at handoff. An answer that arrives before handoff lets the words go as the next turn. The cue appears when the mic is released.
- The notice is one slot. The next send clears it, and a late refusal of the turn before replaces it.
- An error answer that is neither a crew-scope nor a policy refusal shows `(no response)`, as for a typed send, and the release timer runs. Before, the mic listened on with no timer.
- In a group room outside a call, words said over a 1:1 reply that still plays are dropped, and speaking over it does not stop it.
- F342 stays: the gate counts this agent's speech and speech that names nobody, not another member's.

### Rejected

- **Renaming `content` only:** the thread, the refusals, the notes and the overlap stay wrong.
- **Repairing each row inside the controller:** a second send path to keep in step by hand.
- **Re-arming when the open thread changes:** it drops held words without a sign.
- **Keeping the call's draft clearing:** two rules for the same words.
- **A union type for the turn's origin:** one flag is enough.
- **Removing the controller's own post here:** it rewrites about 25 cases of `conversationController.test.ts`. It is the next slice (section 9).

## 3. The change

Apply blocks byte for byte. No two blocks overlap.

### PT

**PT-E1** (M2)

```
<<<<<<< SEARCH
  disarmConversationMode,
  markAgentReplyComplete,
  type ArmOptions,
=======
  disarmConversationMode,
  type ArmOptions,
>>>>>>> REPLACE
```

**PT-E2** (M2)

```
<<<<<<< SEARCH
  admitMessages, claimSpeech, speechScopeKey, speechKeyFor,
  sharedSpeechLedger, markScopeSeen, markScopeLoaded,
=======
  admitMessages, claimSpeech, speechScopeKey,
  sharedSpeechLedger, markScopeSeen, markScopeLoaded,
>>>>>>> REPLACE
```

**PT-E3** (M2)

```
<<<<<<< SEARCH
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): call speech held until the reply ends
=======
  const [sending, setSending] = useState(false);
  const [micTurnPending, setMicTurnPending] = useState(false); // BF-1135: the latest send is an open-mic turn; the composer stays usable
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): open-mic speech held until the reply ends
>>>>>>> REPLACE
```

**PT-E4** (M2)

```
<<<<<<< SEARCH
  // BF-1102: the number of the latest attempt from this view (a send, or a transcript of the 1:1 arm).
=======
  // BF-1102: the number of the latest attempt from this view (a send, typed or spoken).
>>>>>>> REPLACE
```

**PT-E5** (M2)

```
<<<<<<< SEARCH
  // gate source (the AD-922 ``speakingAgentId != null`` rule); ``sendTextRef``
  // lets the meeting ``submitTranscript`` route a transcript through the live
  // group-fan-out send path (DRY) without making the unstable ``sendText``
  // callback an effect dependency.
  const speakingAgentIdRef = useRef<string | null>(null);
  const sendTextRef = useRef<((text: string, spoken?: boolean) => void | Promise<void>) | null>(null);
  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the call's open mic holds through it)
=======
  // gate source (the AD-922 ``speakingAgentId != null`` rule); ``sendTextRef``
  // lets the open mic's ``submitTranscript`` route a transcript through the
  // composer's live send path (DRY) without making the unstable ``sendText``
  // callback an effect dependency.
  const speakingAgentIdRef = useRef<string | null>(null);
  const sendTextRef = useRef<((text: string, spoken?: boolean, openMic?: boolean) => void | Promise<void>) | null>(null);
  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the open mic holds through it)
>>>>>>> REPLACE
```

**PT-E6** (M2)

```
<<<<<<< SEARCH
  // Coexists with the per-reply subscription inside ``armConversationMode``
  // (line ~256): that one fires ``markAgentReplyComplete`` on 'end' to
  // hand back to the controller; this one is purely for PTT gating and
  // does not call into the controller.
=======
  // BF-1135: the open mic reads the same ref for its echo gate and its
  // release timer, in a 1:1 chat and in a call.
>>>>>>> REPLACE
```

**PT-E7** (M2)

```
<<<<<<< SEARCH
  // BF-718: four things can speak a 1:1 reply — this effect, the send round
  // trip, the AD-1062 call greeting, and the BF-290 conversation-mode callback
  // — and each sees a different subset, so they share one claim rather than one
=======
  // BF-718: three things can speak a 1:1 reply — this effect, the send round
  // trip (typed and spoken turns, BF-1135) and the AD-1062 call greeting
  // — and each sees a different subset, so they share one claim rather than one
>>>>>>> REPLACE
```

**PT-E8** (M2)

```
<<<<<<< SEARCH
  const speechLiveIdsRef = useRef(new Set<string>());
  // Speech keys currently being uttered. Losing a claim does NOT prove someone
  // is speaking: the claim may have lost to identical text said earlier, in
  // which case no 'end' will ever fire and anything waiting on one strands.
  const speechInFlightRef = useRef(new Set<string>());
=======
  const speechLiveIdsRef = useRef(new Set<string>());
>>>>>>> REPLACE
```

**PT-E9** (M2)

```
<<<<<<< SEARCH
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays in the call: ``true`` while this agent's reply plays in a
  // call with one crew member (BF-300's gate), ``'group'`` while the meeting voice speaks a crew reply in a group call
  // (its ``speakingAgentId``). A 1:1 chat arm ignores it. The call arm reads the ref when it starts, so an arm made
  // mid-reply listens too.
  const callSpeech: boolean | 'group' = meetingParticipantIds.length < 2 ? ttsActive : speakingAgentId != null && 'group';
  const agentSpeakingRef = useRef<boolean | 'group'>(false);
=======
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays: ``true`` while this agent's reply plays in a call with
  // one crew member (BF-300's gate), ``'chat'`` while it plays in a 1:1 chat (BF-1135), ``'group'`` while the meeting
  // voice speaks a crew reply in a group call (its ``speakingAgentId``). The arm reads the ref when it starts, so an arm
  // made mid-reply listens too.
  const callSpeech: boolean | 'group' | 'chat' = meetingParticipantIds.length < 2
    ? ttsActive && (meetingActive || 'chat')
    : speakingAgentId != null && 'group';
  const agentSpeakingRef = useRef<boolean | 'group' | 'chat'>(false);
>>>>>>> REPLACE
```

**PT-E10** (M2)

```
<<<<<<< SEARCH
        speechInFlightRef.current.add(speechKeyFor(greetingMsg, requestAgentId));
        // AD-1291: a call greeting is a live conversational turn, so it
=======
        // AD-1291: a call greeting is a live conversational turn, so it
>>>>>>> REPLACE
```

**PT-E11** (M2)

```
<<<<<<< SEARCH
  // BF-718: an utterance has ended, so nothing is waiting on it any more.
  // Cleared per AGENT rather than per utterance, deliberately, even though
  // BF-767 now publishes `utterance_id` on the event and the completion
  // listener below correlates on it. This set is keyed by (agent, content) and
  // has no utterance id to match against — the key is minted before
  // `speakResponse` is called, and on the lost-claim path it is never called
  // here at all. Erring toward "not speaking" keeps a missed correlation from
  // stranding the conversation controller, which is the opposite of the
  // failure BF-767 fixes. Over-clearing here is not free (BF-918, #1626: R20):
  // clearing another same-agent key lets a later lost claim on that key skip
  // its wait and complete the turn while that utterance still plays. The
  // alternative is worse:
  // over-matching there ended the wrong turn.
  // BF-918 (#1626, review round 2): or it was dropped. A dispatched utterance that
  // lost the device before any of its audio started ends with 'dropped'
  // (`cancelled-before-audio`), never 'end', and a pre-empted or flushed entry
  // never played at all. Keeping its key made a later identical answer wait on an
  // 'end' that nothing would emit. Same per-agent rule, same direction of error (R20).
  useEffect(() => onSpeechEvent((event) => {
    if (event.type !== 'end' && event.type !== 'dropped') return;
    const ended = event.agent_id;
    for (const key of [...speechInFlightRef.current]) {
      if (!ended || key.startsWith(`agent\u0000${ended}\u0000`)) {
        speechInFlightRef.current.delete(key);
      }
    }
  }), []);

  // BF-718: speak a message because of what it IS, not because of how it got
=======
  // BF-718: speak a message because of what it IS, not because of how it got
>>>>>>> REPLACE
```

**PT-E12** (M2)

```
<<<<<<< SEARCH
  // This speaker and the other three share the ledger's claim, so an ordinary
=======
  // This speaker and the other two share the ledger's claim, so an ordinary
>>>>>>> REPLACE
```

**PT-E13** (M2)

```
<<<<<<< SEARCH
  // BF-1025 S2b-2 (#1959): nothing of this agent plays now, so BF-300's gate opens and the call's echo gate with it
=======
  // BF-1025 S2b-2 (#1959): nothing of this agent plays now, so BF-300's gate opens and the open mic's echo gate with it
>>>>>>> REPLACE
```

**PT-E14** (M2)

```
<<<<<<< SEARCH
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 call, or (S2b-4)
=======
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 chat or call, or (S2b-4)
>>>>>>> REPLACE
```

**PT-E15** (M2)

```
<<<<<<< SEARCH
      speechInFlightRef.current.add(speechKeyFor(msg, agentId));
      // BF-766: `msg.emotion` is undefined for rows persisted before the
=======
      // BF-766: `msg.emotion` is undefined for rows persisted before the
>>>>>>> REPLACE
```

**PT-E16** (M2)

```
<<<<<<< SEARCH
  // AD-1434: ``spoken`` marks recognized speech, whose words a call shows as heard.
  const sendText = useCallback(async (textArg: string, spoken = false) => {
    const requestAgentId = agentId;
    const text = textArg.trim();
    if ((!text && pendingAttachments.length === 0) || sending || progressSendRef.current) return;
=======
  // AD-1434: ``spoken`` marks recognized speech, whose words a call shows as heard.
  // BF-1135 (#2034 F286): ``openMic`` marks a turn the open mic heard, in a chat or a call. It leaves the composer's text
  // and attachments alone and keeps the composer usable while its reply is pending.
  const sendText = useCallback(async (textArg: string, spoken = false, openMic = false) => {
    const requestAgentId = agentId;
    const text = textArg.trim();
    const turnAttachments = openMic ? [] : pendingAttachments;
    if (!text && turnAttachments.length === 0) return;
    if (sending || progressSendRef.current) {
      // BF-1135: REPLY_HOLD_MAX_MS bounds the controller's replyActive predicate, not the age of held words.
      // If an open-mic turn reaches this guard while a send is pending, name the words and release the mic.
      if (openMic) {
        setCrewScopeNotice({ agentId: requestAgentId, text: 'Not sent: your last message has no answer yet. You said: "' + text + '"' });
        disarmConversationMode(); // BF-1135: his next words would meet the same pending answer
      }
      return;
    }
>>>>>>> REPLACE
```

**PT-E17** (M2)

```
<<<<<<< SEARCH
    setInput('');
    setSending(true);
=======
    if (!openMic) setInput('');
    setSending(true);
    setMicTurnPending(openMic);
>>>>>>> REPLACE
```

**PT-E18** (M2)

```
<<<<<<< SEARCH
    const attachmentSummary = pendingAttachments.length
      ? '\n\n' + pendingAttachments.map(a => `[attached: ${a.filename || a.attachment_id}]`).join('\n')
      : '';
    const displayText = (text || '(attachment)') + attachmentSummary;

    const attachmentIds = pendingAttachments.map(a => a.attachment_id);
    const attachmentFilenames = Object.fromEntries(pendingAttachments.flatMap(attachment => {
=======
    const attachmentSummary = turnAttachments.length
      ? '\n\n' + turnAttachments.map(a => `[attached: ${a.filename || a.attachment_id}]`).join('\n')
      : '';
    const displayText = (text || '(attachment)') + attachmentSummary;

    const attachmentIds = turnAttachments.map(a => a.attachment_id);
    const attachmentFilenames = Object.fromEntries(turnAttachments.flatMap(attachment => {
>>>>>>> REPLACE
```

**PT-E19** (M2)

```
<<<<<<< SEARCH
    setPendingAttachments([]);

    if (!requestThreadId
=======
    if (!openMic) setPendingAttachments([]);

    if (!requestThreadId
>>>>>>> REPLACE
```

**PT-E20** (M2)

```
<<<<<<< SEARCH
                ...pendingAttachments.filter(attachment => !draft.attachments.some(existing => existing.attachment_id === attachment.attachment_id)),
              ],
              error: groupRefusal ?? (pendingAttachments.length > 0
                ? 'Message not sent. Attachments retained for retry.' : 'Message not sent. Draft retained for retry.'),
            }));
=======
                ...turnAttachments.filter(attachment => !draft.attachments.some(existing => existing.attachment_id === attachment.attachment_id)),
              ],
              // BF-1135: his spoken words go into an empty composer (`text` above); beside a typed draft this line repeats them.
              error: (groupRefusal ?? (turnAttachments.length > 0
                ? 'Message not sent. Attachments retained for retry.' : 'Message not sent. Draft retained for retry.'))
                + (openMic && draft.text ? ' You said: "' + text + '"' : ''),
            }));
>>>>>>> REPLACE
```

**PT-E21** (M2)

```
<<<<<<< SEARCH
        speechInFlightRef.current.add(speechKeyFor(replyRow, requestAgentId));
        // AD-1291: during a live call this reply is a conversational turn and
        // pre-empts queued narration; in ordinary chat the same text is already
        // on screen, so it takes its turn behind whatever is speaking.
        speakResponse(
          stripMarkdownForSpeech(reply),
          voiceProfile ?? undefined,
          requestAgentId,
          _emotion,
          isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',
=======
        // AD-1291: during a live call this reply is a conversational turn and
        // pre-empts queued narration; so is the reply to an open-mic turn sent
        // outside a call (BF-1135). A turn sent in a call (``callTurn``) whose
        // answer comes after the call ended, and a typed chat turn, are
        // narration: the same text is already on screen, so it takes its turn
        // behind whatever is speaking.
        speakResponse(
          stripMarkdownForSpeech(reply),
          voiceProfile ?? undefined,
          requestAgentId,
          _emotion,
          (openMic && callTurn === null) || isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',
>>>>>>> REPLACE
```

**PT-E22** (M2)

```
<<<<<<< SEARCH
  // AD-985: keep the send ref current so the meeting open-mic's
  // ``submitTranscript`` routes through the live group-fan-out path.
=======
  // AD-985, BF-1135: keep the send ref current so the open mic's
  // ``submitTranscript`` routes through the live send path.
>>>>>>> REPLACE
```

PT-E23 replaces the end of the arm effect: the call arm, the chat arm and the dependency line.

**PT-E23** (M2)

```
<<<<<<< SEARCH
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
      endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (call)
      let ending = false; // BF-1025 S2a: set when this view ends the arm
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
        onCapture: (capture) => {
          openMicRef.current = capture; // BF-1025 S2a
          capture.agentSpeaking(agentSpeakingRef.current); // BF-1025 S2b-2: an arm made while the reply plays listens too
        },
        historyProvider: () => {
          const conv = useStore.getState().agentConversations.get(armAgentId);
          const msgs = conv?.messages ?? [];
          return msgs.slice(-20).map((m) => ({
            role: m.role === 'user' ? 'user' : 'agent',
            content: m.text,
          }));
        },
        // AD-922 meeting-wide echo gate: never transcribe while ANY crew member
        // is mid-TTS (not BF-300's host-filtered ref, which misses non-host
        // speakers — the exact AD-922 lesson).
        // BF-1025 S1 (#1959): in a 1:1 call the reply is spoken by speakResponse, which never sets
        // speakingAgentId, so this agent's own TTS (ttsActiveRef, BF-300) is echo too.
        canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
        // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it.
        replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
        silenceTimeoutMs,
        // Route the utterance through the live group send path (DRY): sendText
        // self-routes to the AD-914 fan-out and useMeetingVoice speaks the
        // crew replies. Fire-and-forget — the controller only awaits the
        // submit's start, then goes to silence_pending (mic stays live).
        submitTranscript: async (text: string) => {
          const send = sendTextRef.current;
          if (send) void send(text, true); // AD-1434: spoken
        },
        // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends.
        onHeldTranscript: (text) => setHeldUtterance(text),
        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)
        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)
        bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (call)
        onBargeIn: stopSpeechForBargeIn, // BF-1025 S2b-2: the Captain spoke over the reply (call)
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
          if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (call)
          if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the call's open mic was released
          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again
          setCallMicOn(state !== 'inactive'); // AD-1434
        },
      });
      return () => {
        ending = true;
        openMicRef.current = null;
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (call)
        setCallMicOn(false); // AD-1434: and so does the live-mic flag
        disposeConversation();
      };
    }

    // 1:1 path. BF-623: Conversation mode is ITSELF the voice opt-in — arming
    // the hot mic depends ONLY on the mic-mode selection, not on the global
    // Ship's-Computer ``voiceEnabled`` flag (the bug) and not on the per-agent
    // TTS toggle either. The open mic is an INPUT affordance; whether the
    // agent's reply is SPOKEN is decided per-reply in ``onAgentReply`` through
    // the BF-671 live output policy (call audio in an active call, per-agent TTS
    // otherwise), so the Captain can talk to an agent and read text replies
    // without enabling any voice output.
    //
    // BF-918 (#1626, review round 3, C F1): a completion a reply of THIS arm
    // sets up is retired when React's cleanup ends the arm (an unmount, or a
    // re-run of this effect) and when the controller delivers 'inactive' to
    // this arm (a newer arm, a pre-emption, the silence timer).
    // `markAgentReplyComplete` completes whichever arm owns the controller when
    // it is called, so a listener that outlived its arm ended the next arm's
    // turn on its own late 'end' or 'dropped'. Not covered (review rounds 4 and
    // 5): the controller does not always deliver 'inactive' (R21 in BF-918's
    // contract names the case); an arm it does not tell keeps its listeners
    // until React's cleanup. The reply counter is per arm for the same reason.
    // `onAgentReply` needs no liveness check of its own: the controller calls
    // it only while this arm owns it.
    const pendingReplies = new Set<() => boolean>();
    const retirePendingReplies = (): void => {
      for (const retireReply of [...pendingReplies]) retireReply();
    };
    let replyTurn = 0;
    let armNoticeAttempt = 0; // BF-1102: the attempt number of this arm's latest transcript
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)
      bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (chat)
      historyProvider: () => {
        const conv = useStore.getState().agentConversations.get(armAgentId);
        return historyTurns(conv?.messages).map((m) => ({ // BF-1111 (#2034 F268): the turns only
          role: m.role === 'user' ? 'user' : 'agent',
          content: m.text,
        }));
      },
      onTranscript: (text: string) => {
        setInput(text);
        armNoticeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this open-mic turn is now the latest attempt
        setCrewScopeNotice(null); // BF-1102: a new open-mic turn; a refusal of it shows its own notice
      },
      // BF-1102 (#2034 F9): a voice turn the route's crew-scope check refused is shown above the composer, not dropped,
      // unless a newer attempt has started since this arm's latest transcript (the notice is one slot).
      onRefused: (notice: string) => {
        if (crewScopeAttemptRef.current !== armNoticeAttempt) return; // BF-1102: a newer attempt owns the notice
        setCrewScopeNotice({ agentId: armAgentId, text: notice });
      },
      // BF-290: wire agent-reply path. Without this the controller posts the
      // user transcript, gets a reply, calls _opts?.onAgentReply?.(replyText)
      // which is undefined, advances to agent_speaking, and waits forever
      // for markAgentReplyComplete() to be called. Stuck state blocks the
      // next mic press because armConversationMode returns early when armed.
      onAgentReply: (replyText: string) => {
        // BF-918 (review rounds 2 and 3): this reply now holds this arm's turn.
        const ourTurn = ++replyTurn;
        // 1. Append to the per-agent conversation so the operator sees it
        // in the DM thread.
        useStore.getState().addAgentMessage(armAgentId, 'agent', replyText);
        // 2. Speak it (when TTS is enabled for this agent) and signal
        // controller completion when the TTS 'end' event fires. When TTS
        // is disabled, signal completion immediately so the controller
        // advances to silence_pending and the silence timer can run.
        //
        // BF-718: claim first, so the transcript effect does not also speak the
        // message this just appended. This runs synchronously during the
        // controller callback, before React re-renders, so it wins the claim
        // and keeps ownership of the turn-taking signal below.
        const replyMsg: AgentProfileMessage = {
          id: '', role: 'agent', text: replyText, timestamp: 0, authorId: armAgentId,
        };
        const claimed = claimSpeech(
          speechLedgerRef.current,
          speechScopeKey(
            resolveProfileThreadId(
              threadId,
              useStore.getState().activeProfileThreadId,
              useStore.getState().threadIdByAgent,
              armAgentId,
            ),
            armAgentId,
          ),
          replyMsg,
        );
        // Audio off: nothing will ever emit an 'end', so signal immediately or
        // the controller waits forever in agent_speaking and the next mic press
        // is refused (BF-290).
        if (!isOutputAudioEnabledNow(armAgentId)) {
          markAgentReplyComplete();
          return;
        }
        // BF-718: losing the claim does NOT prove someone is speaking. It also
        // happens when identical text was said earlier in this scope, in which
        // case no utterance exists and no 'end' will ever arrive — waiting on
        // one would strand the controller worse than the bug being fixed.
        // Only wait when this exact content is genuinely in flight.
        const speechKey = speechKeyFor(replyMsg, armAgentId);
        if (!claimed && !speechInFlightRef.current.has(speechKey)) {
          markAgentReplyComplete();
          return;
        }
        // Subscribe BEFORE speakResponse so we don't race the 'start' event.
        // Set up whether or not this callback won: losing to an utterance that
        // IS in flight means completion has to track that utterance's end, or
        // the barge-in guard detaches and the silence timer starts while the
        // agent is still audibly talking.
        //
        // BF-767: correlate on the UTTERANCE, not the agent. speakResponse's
        // first action is to cancel whatever is speaking, and that cancellation
        // emits a terminal 'end' carrying this same agent_id — straight into the
        // listener armed one line earlier, for an utterance that has not started.
        // The turn was completing on the death rattle of the one it cancelled.
        // ``ourUtteranceId`` is only ever written from THIS call's return value,
        // so the superseded utterance's id can never match it — and because the
        // match is on id rather than on "not yet known", it holds whether that
        // stale 'end' arrives synchronously inside speakResponse (Piper pause)
        // or in a later task (real browsers queue both pause and cancel).
        let ourUtteranceId: number | undefined;
        let completed = false;
        const retire = (): boolean => {
          if (completed) return false;
          completed = true;
          pendingReplies.delete(retire);
          try { unsub(); } catch { /* Tier-2 */ }
          return true;
        };
        const complete = (): void => {
          if (retire()) markAgentReplyComplete();
        };
        const unsub = onSpeechEvent((event) => {
          // BF-918 (#1626, review round 2): this reply's OWN utterance never reached
          // audio (a stop, or a newer dispatch, before its first 'start'), so its
          // terminal event is 'dropped' and no 'end' is coming. Retire this
          // listener, and complete the turn only if no later reply of this arm has
          // taken the controller since: a late 'dropped' must not end a newer turn.
          // Never a synthetic 'end' (BF-767). The lost-claim path cannot know the id
          // and keeps waiting on the agent's 'end' (BF-718) until its arm ends.
          if (event.type === 'dropped') {
            if (!claimed || event.utterance_id !== ourUtteranceId) return;
            if (replyTurn !== ourTurn) { retire(); return; }
            complete();
            return;
          }
          if (event.type !== 'end') return;
          // BF-918 M6 (#1626): a newer reply of this arm has taken the turn since this
          // one was set up, so this reply's turn is over. Completing now would end the
          // newer turn: `markAgentReplyComplete` completes whichever turn the controller
          // holds. A superseded listener has nothing left to complete, so any 'end'
          // retires it (the 'dropped' branch above does the same for its own drop).
          if (replyTurn !== ourTurn) {
            retire();
            return;
          }
          // BF-767: strict equality. An 'end' with NO agent_id used to match
          // every agent, so an unattributed utterance elsewhere in the app
          // could close this turn.
          if (event.agent_id !== armAgentId) return;
          // Lost the claim: a different caller owns the in-flight utterance and
          // we cannot know its id, so that path stays agent-scoped (BF-718 —
          // requiring an id we can never learn would strand the controller).
          if (claimed && event.utterance_id !== ourUtteranceId) return;
          // BF-918 M7 (#1626): under AD-1071 pipelining every sentence fires an 'end'
          // with the reply's id, and `final: false` says more of it will play (M5).
          // Completing on it moved the controller to `silence_pending` mid-reply, so
          // barge-in stopped working and the silence timer started early. The last
          // sentence, or a stop while one plays, carries `final: true`; every other
          // 'end' carries no `final` and completes as before. A stop between two
          // sentences emits no further 'end': barge-in, its one production cause, moves
          // the controller itself (GUARD 2's later dispatch is BF-918's R32).
          if (event.final === false) return;
          complete();
        });
        // BF-918 (review round 3): this arm's end retires the listener, claimed or
        // not, and it is in the set before speakResponse can emit anything for it.
        pendingReplies.add(retire);
        if (!claimed) return;
        speechInFlightRef.current.add(speechKey);
        ourUtteranceId = speakResponse(
          stripMarkdownForSpeech(replyText), voiceProfile ?? undefined, armAgentId,
          undefined, 'interactive', speechOwner,
        );
        // No TTS engine at all — nothing will ever emit an 'end' (BF-290).
        if (ourUtteranceId === undefined) complete();
      },
      onStateChange: (state) => {
        console.info(`AD-747/BF-290: conversation state for ${armAgentId}: ${state}`);
        // BF-918 (review round 3): the controller has ended this arm (a newer arm
        // took it, a pre-emption, the silence timer, or this arm's own dispose).
        // Nothing re-arms these options, so retiring is enough.
        if (state === 'inactive') retirePendingReplies();
        if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (chat)
        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released
        if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the chat's open mic listens again
      },
    };
    console.info(`AD-760: mic mode ${mode} armed for agent ${armAgentId}`);
    const disposeConversation = armConversationMode(armOpts);
    // BF-918 (review round 3): React ends the arm here (an unmount, or a change
    // of any dependency below). Retire first, whether or not the controller
    // still tells this arm it is inactive; disposing may then notify again,
    // which finds nothing left.
    return () => {
      ending = true;
      openMicRef.current = null;
      retirePendingReplies();
      notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (chat)
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);
=======
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
    } else {
      console.info(`AD-760: mic mode ${mode} armed for agent ${armAgentId}`);
    }

    // BF-1135 (#2034 F286, F269, F282, F283, F270): one arm for the 1:1 chat and the call. Each spoken turn goes through
    // ``sendText``, so its history, thread, refusals, vessel notes and speech are those of a typed turn.
    //
    // BF-623: Conversation mode is ITSELF the voice opt-in. Outside a call, arming depends ONLY on the mic-mode
    // selection, not on the global Ship's-Computer ``voiceEnabled`` flag and not on the per-agent TTS toggle. Whether a
    // reply is SPOKEN is decided for each reply, in ``sendText``, by the BF-671 live output policy, so the Captain can
    // talk to an agent and read text replies without enabling any voice output.
    //
    // The open thread is read from the tab's last render (``transcriptOwnerRef``) and is not a dependency: a re-arm
    // would drop held speech.
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    const heldIn: string[] = []; // BF-1135: the thread open at each of his held utterances
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => {
        openMicRef.current = capture; // BF-1025 S2a
        capture.agentSpeaking(agentSpeakingRef.current); // BF-1025 S2b-2: an arm made while the reply plays listens too
      },
      // AD-922 meeting-wide echo gate: never transcribe while ANY crew member
      // is mid-TTS (not BF-300's host-filtered ref, which misses non-host
      // speakers — the exact AD-922 lesson).
      // BF-1025 S1 (#1959): a 1:1 reply is spoken by speakResponse, which never sets speakingAgentId, so this agent's own
      // TTS (ttsActiveRef, BF-300) is echo too.
      canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
      // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it.
      replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
      // Fire-and-forget: the controller only awaits the submit's start, then goes to silence_pending (mic stays live).
      submitTranscript: async (text: string) => {
        const heldThreads = heldIn.splice(0);
        // BF-1135: held words are fenced against the thread from the tab's last render. The controller joins them into one
        // text, so one utterance said elsewhere keeps all of it back. Words said before the chat had a thread name none:
        // the first answer names one.
        if (heldThreads.some((id) => id !== transcriptOwnerRef.current.threadId)) {
          setCrewScopeNotice({
            agentId: armAgentId,
            text: `Not sent: you opened another chat while your words waited. You said: "${text}"`,
          });
          return;
        }
        const send = sendTextRef.current;
        if (send) void send(text, true, true);
      },
      // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends. The
      // controller reports null just before it submits the held words, so ``heldIn`` is emptied by the submit, not here.
      onHeldTranscript: (text) => {
        const saidIn = transcriptOwnerRef.current.threadId;
        if (text !== null && saidIn !== undefined) heldIn.push(saidIn);
        setHeldUtterance(text);
      },
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue
      // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled, and what a barge-in does.
      bargeInEnabled,
      onBargeIn: stopSpeechForBargeIn,
      onStateChange: (state) => {
        console.info(meetingActive
          ? `AD-985: meeting conversation state: ${state}`
          : `AD-747/BF-290: conversation state for ${armAgentId}: ${state}`);
        if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
        if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm
        // BF-1025 S2a: the controller released the open mic, or it listens again.
        if (state === 'inactive' && !ending) setOpenMicReleased(true);
        if (state !== 'inactive') setOpenMicReleased(false);
        setCallMicOn(meetingActive && state !== 'inactive'); // AD-1434: the call's open mic only
      },
    };
    const disposeConversation = armConversationMode(armOpts);
    return () => {
      ending = true;
      openMicRef.current = null;
      setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
      notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced
      setCallMicOn(false); // AD-1434: and so does the live-mic flag
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);
>>>>>>> REPLACE
```

**PT-E24** (M2)

```
<<<<<<< SEARCH
      {/* BF-1088 (#2183): call speech the controller holds until the reply ends, then sends as the next turn. */}
=======
      {/* BF-1088 (#2183), BF-1135: open-mic speech the controller holds until the reply ends, then sends as the next turn. */}
>>>>>>> REPLACE
```

**PT-E25** (M2)

```
<<<<<<< SEARCH
      {crewScopeNotice !== null && crewScopeNotice.agentId === agentId && (
=======
      {/* BF-1135: also open-mic words that were not sent: another thread was opened, or the turn before has no answer yet. */}
      {crewScopeNotice !== null && crewScopeNotice.agentId === agentId && (
>>>>>>> REPLACE
```

**PT-E26** (M2)

```
<<<<<<< SEARCH
          placeholder="Message..."
          disabled={sending}
=======
          placeholder="Message..."
          disabled={sending && !micTurnPending}
>>>>>>> REPLACE
```

### CC

**CC-E1** (M2)

```
<<<<<<< SEARCH
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For a call arm (``submitTranscript``
   *  given) that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by a 1:1 chat arm, whose
   *  detector follows ``agent_speaking``. BF-1025 S2b-4: ``'group'`` is ``true`` for a crew reply in a group call, and
   *  its episode line reads ``path=group``. A detector keeps the path it attached with until it detaches. */
  agentSpeaking(playing: boolean | 'group'): void;
=======
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For an arm given ``submitTranscript``
   *  that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by an arm without
   *  ``submitTranscript``, whose detector follows ``agent_speaking``. BF-1025 S2b-4: ``'group'`` is ``true`` for a crew
   *  reply in a group call, and its episode line reads ``path=group``; BF-1135: ``'chat'`` is ``true`` for a reply in a
   *  1:1 chat outside a call (``path=chat``). A detector keeps the path it attached with until it detaches. */
  agentSpeaking(playing: boolean | 'group' | 'chat'): void;
>>>>>>> REPLACE
```

**CC-E2** (M2)

```
<<<<<<< SEARCH
  /** AD-985: group-meeting submission override. When provided, a completed
   *  utterance is handed to this callback INSTEAD of the built-in 1:1
   *  ``/api/agent/{id}/chat`` POST — the meeting path routes it to the group
   *  fan-out (``POST /api/threads/{id}/messages``). The crew's replies are
   *  spoken externally (``useMeetingVoice``), so the controller does NOT manage
=======
  /** AD-985: submission override. When provided, a completed utterance is
   *  handed to this callback INSTEAD of the built-in 1:1
   *  ``/api/agent/{id}/chat`` POST. BF-1135: the profile chat gives it for a
   *  1:1 chat and for a call, and sends the turn as the composer does. The
   *  replies are spoken by the view, so the controller does NOT manage
>>>>>>> REPLACE
```

**CC-E3** (M2)

```
<<<<<<< SEARCH
   *  Returns ``false`` when the mic must NOT listen right now — in a meeting
   *  that is ``speakingAgentId != null`` (any crew member mid-TTS), so the mic
   *  never transcribes the crew's own speech (the AD-922 meeting-wide echo
   *  gate). A dropped echo refreshes the silence timer (room activity keeps the
   *  session alive). When omitted, all transcripts are accepted (the 1:1 path,
   *  which has its own BF-300 host-filtered guard). */
=======
   *  Returns ``false`` when the mic must NOT listen right now: the profile
   *  chat returns ``false`` while the meeting voice speaks (AD-922) or this
   *  agent's own TTS plays (BF-300). A dropped echo refreshes the silence
   *  timer (room activity keeps the session alive). When omitted, all
   *  transcripts are accepted. */
>>>>>>> REPLACE
```

**CC-E4** (M2)

```
<<<<<<< SEARCH
  /** BF-1025 S1 (#1959): the call path's "the agent's turn is not over" signal (a reply is pending or
   *  speech is playing). When given, the release timer counts only quiet time: it disarms after
   *  ``silenceTimeoutMs`` with this false, and trusts it for at most REPLY_HOLD_MAX_MS after the
   *  Captain's last utterance. When omitted (the 1:1 path, which starts the timer at TTS end through
   *  ``markAgentReplyComplete``), the timer is unchanged. */
=======
  /** BF-1025 S1 (#1959): the "the agent's turn is not over" signal (a reply is pending or speech is
   *  playing). When given, the release timer counts only quiet time: it disarms after
   *  ``silenceTimeoutMs`` with this false, and trusts it for at most REPLY_HOLD_MAX_MS from
   *  the release period's start. When omitted, the timer runs once, from the moment
   *  ``markAgentReplyComplete`` or the submit starts it. */
>>>>>>> REPLACE
```

**CC-E5** (M2)

```
<<<<<<< SEARCH
let _agentPlaying: boolean | 'group' = false; // BF-1025 S2b-2: the call arm's view reports the agent's reply playing (agentSpeaking); S2b-4: 'group'
=======
let _agentPlaying: boolean | 'group' | 'chat' = false; // BF-1025 S2b-2: the view reports the agent's reply playing (agentSpeaking); S2b-4: 'group'; BF-1135: 'chat'
>>>>>>> REPLACE
```

**CC-E6** (M2)

```
<<<<<<< SEARCH
 *  in the episode line: ``chat`` (``agent_speaking``), ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking``) or
 *  ``group`` (BF-1025 S2b-4, ``agentSpeaking('group')``). */
=======
 *  in the episode line: ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking(true)``), ``group`` (BF-1025 S2b-4,
 *  ``agentSpeaking('group')``) or ``chat`` (BF-1135, ``agentSpeaking('chat')``; also ``agent_speaking``). */
>>>>>>> REPLACE
```

**CC-E7** (M2)

```
<<<<<<< SEARCH
function _agentSpeaking(owner: ControllerOwner, playing: boolean | 'group'): void {
  if (!_owns(owner)) return;
  if (owner.opts.submitTranscript === undefined) return; // BF-1025 S2b-2: a 1:1 chat arm's detector follows agent_speaking
=======
function _agentSpeaking(owner: ControllerOwner, playing: boolean | 'group' | 'chat'): void {
  if (!_owns(owner)) return;
  if (owner.opts.submitTranscript === undefined) return; // BF-1025 S2b-2: without it the detector follows agent_speaking
>>>>>>> REPLACE
```

**CC-E8** (M2)

```
<<<<<<< SEARCH
    _attachBargeIn(owner, _agentPlaying === 'group' ? 'group' : 'call', () => _onCallBargeIn(owner)); // BF-1025 S2b-4
=======
    _attachBargeIn(owner, _agentPlaying === true ? 'call' : _agentPlaying, () => _onCallBargeIn(owner));
>>>>>>> REPLACE
```

The controller's remaining comments that speak of "the 1:1 path" or "the call path" describe code that the next slice removes or renames. They stay until then.

## 4. Tests

| Key | File |
|---|---|
| TP | `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135.test.tsx` (new) |
| T290 | `ui/src/__tests__/ProfileChatTab.bf290.test.tsx` |
| T718 | `ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx` |
| T767 | `ui/src/components/profile/__tests__/ProfileChatTab.bf767.test.tsx` (deleted: `git rm`) |
| T918 | `ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx` (replaced) |
| TAC | `ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx` |
| TF9 | `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx` |
| TPS | `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` |
| TVW | `ui/src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx` |
| TBI | `ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts` |

- stage `tests` = TP, T290-E1 to T290-E4, T718-E1 to T718-E4, T918, TAC-E1 to TAC-E8, TF9-E1 to TF9-E13, TPS-E1, TPS-E2, TVW-E1, TVW-E2, TBI-E1, and T767 deleted

**New and ported cases**

| Case | Proves | On the base (by reading) |
|---|---|---|
| O-1 | two spoken turns through the real controller and tab: the second body has both sides of the first under `text`, and the open thread's id | red: no `thread_id` in the first body |
| O-2 [an ordinary chat], [a call] | the draft and the attachment stay, the composer takes typing, Enter waits | red: `attachment_ids` is missing (chat), holds the file (call) |
| O-3 | speech in a group room goes to the room; the reply is text only | red: 0 room posts |
| O-4 | a policy refusal is shown | red: no notice |
| O-5 | a vessel note is a system row, not spoken | red: an agent row |
| O-6 | overlap is held, shown, then sent with the first turn in its history | red: 2 posts at once |
| O-7 [an ordinary chat], [an ordinary chat, back in the first thread], [a call, named by the threadId prop] | held words, some of them said in another thread, go to neither thread; the notice repeats all of them; the arm survives the switch | red: 2 posts at once (chat); the first held words are gone after the re-arm (call) |
| O-8 | held words in a chat with no thread go to the thread the first answer names | red: 2 posts at once |
| O-9 | the reply is spoken as `interactive` with its emotion; speaking over it stops it; his words go | red: no emotion |
| O-10 | with barge-in off, words during the reply are dropped, and words after it are sent | red: the echo is posted |
| O-11 [a typed draft], [an empty composer], [a typed draft, in a group call] | a room post answered with an error does not lose his words | red: 0 room posts (chat); the draft is gone and the line does not repeat his words (call) |
| O-12 | speech holds the release timer; quiet after it releases the mic and shows the cue | red: `inactive` during the speech |
| O-13 | a typed send still disables the composer | passes: a guard |
| O-14 [an ordinary chat], [a call] | words still held when the 180 s bound passes and the answer has not come are named, and the mic is released | red: 2 posts at once (chat); no notice (call) |
| O-15 | the answer to a call turn that comes after the call ended is spoken as narration | passes: a guard |
| O-16 | a new voice profile during a call does not drop held words | red: the re-arm drops them |
| TAC R-UI3, R-UI4, Q1 | the release time comes from the settings; a submit during a pending send posts nothing | pass: controls. Only their handle to the arm changes |
| T718 "closes the open mic's echo gate" | a reply the socket delivers first closes the gate and holds the timer | red: no `canListen` |
| T918 C15, C16 (two runs), C18 | the pipelined reply: the gate, and barge-in during and between sentences | red: a post during the reply; state `listening` |
| T918 C19 to C24 | BF-300's gate and the meeting arm. C20 now stops speech from elsewhere, because a barge-in opens the gate at once | pass: guards |
| TBI S13 | the `path=chat` line | red: `path=call` |

**Retired, with the reason**

- **T290:** two `onAgentReply` cases. The tab passes no such callback. O-1, O-9 and TAC's two ordinary-chat cases cover what they protected.
- **T718:** "waits for the winning utterance", "does not wait for an utterance that never existed", "signals conversation-mode completion at once". No turn waits for a completion signal now. The gate case replaces the first.
- **T767, 3 cases:** they pin completion by utterance id, which no longer exists.
- **T918 C1 to C14 and C17:** the in-flight set and the per-arm completion listener they pin are gone. C13 and C14 pinned which of two replies that listener completed. Two replies can still overlap (words said between an answer and its first sound are a new turn), but no turn waits for the end of either. C15 covers words heard while the gate is closed.

**TP (new file `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135.test.tsx`):** (M1)

```tsx
/** BF-1135 (#2034 F286, F269, F282, F283, F270): in conversation mode the 1:1 chat sends each spoken turn through the
 *  composer's own send path.
 *
 *  Real ProfileChatTab, conversation controller, barge-in detector and mic arbiter. Doubles only at the edges: the
 *  network, the speech-to-text and voice-activity taps, speech output (a bus on which `stopSpeaking` ends what plays) and
 *  the meeting voice. `speakResponse` records its call and starts nothing; a case starts speech itself (`agentSpeaks`).
 */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type SpeechEvent = { type: 'start' | 'end'; agent_id: string; utterance_id: number; final?: boolean };
type PcmHandler = { onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void };

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<PcmHandler>(),
}));

const speech = vi.hoisted(() => {
  const listeners = new Set<(event: SpeechEvent) => void>();
  let playing: string | null = null;
  const emit = (event: SpeechEvent): void => {
    for (const listener of [...listeners]) listener(event);
  };
  return {
    listeners,
    start(agentId: string): void {
      playing = agentId;
      emit({ type: 'start', agent_id: agentId, utterance_id: 1 });
    },
    stop(): void {
      if (playing === null) return;
      const agentId = playing;
      playing = null;
      emit({ type: 'end', agent_id: agentId, utterance_id: 1, final: true });
    },
    reset(): void {
      listeners.clear();
      playing = null;
    },
  };
});

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  stopSpeaking: vi.fn(),
  speakMeetingReplies: vi.fn(),
  /** One function for every render, as production's `useCallback` is: the open mic's arm depends on it. */
  stopMeetingReplies: vi.fn(),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: mocks.stopSpeaking,
  stopSpeakingFor: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: (listener: (event: SpeechEvent) => void) => {
    speech.listeners.add(listener);
    return () => { speech.listeners.delete(listener); };
  },
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: PcmHandler) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
}));

vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: null,
    stopReplies: mocks.stopMeetingReplies,
  }),
}));

vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { resetSharedSpeechLedger } from '../speechLedgerStore';
import { useStore, type AD791aChatThreadView, type ComposerDraft } from '../../../store/useStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import type { Agent, ChatAttachment } from '../../../store/types';
import {
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'bf1135-host';
const PEER_ID = 'bf1135-peer';
/** The agent's default thread, a second 1:1 thread (the one a case opens), and a room of two crew members. */
const DEFAULT_THREAD = 'dm-default';
const OPEN = 'dm-second';
const ROOM = 'room';
const CHAT_URL = `/api/agent/${AGENT_ID}/chat`;
const POLICY = 'Policy refused this request (rbac). Nothing was sent.';
const CUE_TEXT = 'Open mic off. Press the mic to turn it back on.';
const NOT_SENT = 'Message not sent. Draft retained for retry.';
/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
const ATTACHMENT: ChatAttachment = {
  attachment_id: 'a'.repeat(64), url: '/a', mime: 'text/plain', sha256: 'a'.repeat(64), size_bytes: 1, filename: 'notes.txt',
};

type JsonValue = Record<string, unknown>;
type Answer = { status: number; body: JsonValue };
type Deferred<T> = { promise: Promise<T>; resolve: (value: T) => void };

/** The chat route's answers, in order; when it is empty the route answers "Answer.". */
let chatAnswers: Array<Answer | Promise<Answer>>;
let roomAnswer: Answer;
/** The voice profile the agent's profile route names; null for none. */
let voiceProfile: JsonValue | null;
let snapshotBefore: ConfigSnapshot | null;

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

function ok(body: JsonValue): Answer {
  return { status: 200, body };
}

function toResponse({ status, body }: Answer): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return toResponse(ok({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
    }
    if (url.endsWith('/chat/history')) return toResponse(ok({ memories: [] }));
    if (url === `/api/agent/${AGENT_ID}/profile`) return toResponse(ok(voiceProfile === null ? {} : { voiceProfile }));
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return toResponse(ok({ thread_id: threadId, messages: [] }));
    }
    if (url === `/api/threads/${ROOM}/messages` && method === 'POST') return toResponse(roomAnswer);
    if (url === CHAT_URL && method === 'POST') return toResponse(await (chatAnswers.shift() ?? ok({ response: 'Answer.' })));
    return toResponse(ok({}));
  }));
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

function mkThread(id: string, participants: string[], metadata: JsonValue = {}): AD791aChatThreadView {
  return { id, title: id, participants, created_at: 1, last_active_at: 1, metadata };
}

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map(),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    threadMessages: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    meetingChatVisible: true,
    callAudioEnabled: true,
    typingAgent: null,
    voiceEnabled: false,
    chatDrafts: {},
    composerDrafts: new Map(),
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

/** The profile chat in conversation mode with its open mic armed: on `openThread` as the full HXI opens one
 *  (`activeProfileThreadId`), or, for null, a chat that has no thread yet. With `call` every thread has a live call. The
 *  function it returns opens another thread the same way, or, with `prop`, through the `threadId` prop, as CompactApp and
 *  MobileShell do. */
async function mount(
  openThread: string | null, opts: { tts?: boolean; call?: boolean; prop?: boolean } = {},
): Promise<(threadId: string) => Promise<void>> {
  const live: JsonValue = opts.call ? { meeting_active: true } : {};
  const tab = (threadId: string | null) => (opts.prop && threadId !== null
    ? <ProfileChatTab agentId={AGENT_ID} threadId={threadId} /> : <ProfileChatTab agentId={AGENT_ID} />);
  localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, opts.tts ? '1' : '0');
  const threads = openThread === null ? [] : [
    mkThread(DEFAULT_THREAD, ['captain', AGENT_ID], { is_default: true, ...live }),
    mkThread(OPEN, ['captain', AGENT_ID], live),
    mkThread(ROOM, ['captain', AGENT_ID, PEER_ID], live),
  ];
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: openThread,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')], [PEER_ID, mkAgent(PEER_ID, 'Peer')]]),
    threadIdByAgent: openThread === null ? new Map() : new Map([[AGENT_ID, DEFAULT_THREAD]]),
    chatThreads: new Map(threads.map((thread) => [thread.id, thread])),
  });
  let view!: ReturnType<typeof render>;
  await act(async () => { view = render(tab(openThread)); await flush(); });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
  return async (threadId) => {
    await act(async () => {
      if (opts.prop) view.rerender(tab(threadId));
      else useStore.setState({ activeProfileThreadId: threadId });
      await flush();
    });
  };
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const listener of [...hardware.transcripts]) listener(text); await flush(); });
}

function agentSpeaks(): void {
  act(() => { speech.start(AGENT_ID); });
}

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function voiceFrames(count: number): void {
  act(() => {
    for (let i = 0; i < count; i += 1) {
      for (const handler of [...hardware.pcm]) handler.onFrame?.(LOUD, 16000, 0.95);
    }
  });
}

async function settle(pending: Deferred<Answer>, answer: Answer): Promise<void> {
  await act(async () => { pending.resolve(answer); await flush(); });
}

async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

function postsTo(url: string): JsonValue[] {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as JsonValue);
}

const chatPosts = (): JsonValue[] => postsTo(CHAT_URL).filter((body) => body.system_trigger !== true);
const said = (): unknown[] => chatPosts().map((body) => body.message);
const roomPosts = (): JsonValue[] => postsTo(`/api/threads/${ROOM}/messages`);

function rows(threadId: string): Array<{ role: string; text: string }> {
  return (useStore.getState().threadMessages.get(threadId) ?? []).map(({ role, text }) => ({ role, text }));
}

function conversation(): Array<{ role: string; text: string }> {
  return (useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? []).map(({ role, text }) => ({ role, text }));
}

const composer = (): HTMLInputElement => screen.getByPlaceholderText<HTMLInputElement>('Message...');
const draftOf = (threadId: string): ComposerDraft | undefined => useStore.getState().composerDrafts.get(`thread:${threadId}`);
const heldText = (): string | null => screen.queryByTestId('bf1088-held-utterance')?.textContent ?? null;
const noticeText = (): string | null => screen.queryByTestId('bf1102-crew-scope-notice')?.textContent ?? null;

function type(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
}

async function pressEnter(): Promise<void> {
  await act(async () => { fireEvent.keyDown(composer(), { key: 'Enter' }); await flush(); });
}

beforeEach(() => {
  for (const mock of Object.values(mocks)) mock.mockReset();
  mocks.stopSpeaking.mockImplementation(() => { speech.stop(); });
  hardware.transcripts.clear();
  hardware.pcm.clear();
  speech.reset();
  resetSharedSpeechLedger();
  resetMicArbiter();
  _resetConversationControllerForTests();
  chatAnswers = [];
  roomAnswer = ok({ id: 'room-1', thread_id: ROOM, per_agent_replies: [] });
  voiceProfile = null;
  snapshotBefore = useSettingsStore.getState().snapshot;
  localStorage.clear();
  resetStore();
  installNetwork();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useSettingsStore.setState({ snapshot: snapshotBefore });
  localStorage.clear();
  resetStore();
});

describe('BF-1135 the 1:1 chat\'s open mic sends through the composer\'s send path', () => {
  it('O-1 the second spoken turn posts both sides of the first under text, in the open thread', async () => {
    chatAnswers = [ok({ response: 'Two seven zero.', thread_id: OPEN }), ok({ response: 'Warp four.', thread_id: OPEN })];
    await mount(OPEN);

    await captainSays('What is our heading?');
    expect(chatPosts()).toHaveLength(1);
    expect(chatPosts()[0]).toMatchObject({ message: 'What is our heading?', thread_id: OPEN, history: [] });

    await captainSays('And our speed?');
    expect(chatPosts()).toHaveLength(2);
    expect(chatPosts()[1]).toMatchObject({
      message: 'And our speed?',
      thread_id: OPEN,
      attachment_ids: [],
      history: [
        { role: 'user', text: 'What is our heading?' },
        { role: 'agent', text: 'Two seven zero.' },
      ],
    });
    expect(rows(OPEN)).toEqual([
      { role: 'user', text: 'What is our heading?' },
      { role: 'agent', text: 'Two seven zero.' },
      { role: 'user', text: 'And our speed?' },
      { role: 'agent', text: 'Warp four.' },
    ]);
    expect(rows(DEFAULT_THREAD)).toEqual([]);
  });

  it.each([['an ordinary chat', false], ['a call', true]] as Array<[string, boolean]>)(
    'O-2 a spoken turn leaves the draft and the attachment, and the composer stays usable [%s]',
    async (_kind, call) => {
      const pending = deferred<Answer>();
      chatAnswers = [pending.promise];
      await mount(OPEN, { call });
      type('typed draft');
      act(() => {
        useStore.getState().updateComposerDraft(`thread:${OPEN}`, (draft) => ({ ...draft, attachments: [ATTACHMENT] }));
      });
      expect(draftOf(OPEN)).toMatchObject({ text: 'typed draft', attachments: [ATTACHMENT] });

      await captainSays('spoken words');
      expect(chatPosts()).toHaveLength(1);
      expect(chatPosts()[0].attachment_ids).toEqual([]);
      expect(said()).toEqual(['spoken words']);
      expect(composer().value).toBe('typed draft');
      expect(composer().disabled).toBe(false);

      type('typed draft, longer');
      await pressEnter();
      expect(said()).toEqual(['spoken words']);
      expect(composer().value).toBe('typed draft, longer');

      await settle(pending, ok({ response: 'Noted.', thread_id: OPEN }));
      expect(draftOf(OPEN)).toMatchObject({ text: 'typed draft, longer', attachments: [ATTACHMENT] });
      await pressEnter();
      expect(said()).toEqual(['spoken words', 'typed draft, longer']);
      expect(chatPosts()[1].attachment_ids).toEqual([ATTACHMENT.attachment_id]);
    },
  );

  it('O-3 in a group room without a call speech goes to the room, and the reply stays text', async () => {
    roomAnswer = ok({
      id: 'room-1', thread_id: ROOM, per_agent_replies: [{ agent_id: PEER_ID, callsign: 'Peer', text: 'All stations ready.' }],
    });
    await mount(ROOM, { tts: true });

    await captainSays('Crew report');
    expect(roomPosts().map((body) => body.body)).toEqual(['Crew report']);
    expect(chatPosts()).toEqual([]);

    await advance(20_000);
    expect(rows(ROOM)).toContainEqual({ role: 'agent', text: 'All stations ready.' });
    expect(mocks.speakResponse).not.toHaveBeenCalled();
    expect(mocks.speakMeetingReplies).not.toHaveBeenCalled();
  });

  it('O-4 a policy refusal of a spoken turn is shown above the composer and adds no agent row', async () => {
    chatAnswers = [{ status: 403, body: { error: 'intent_denied', reason: 'rbac' } }];
    await mount(OPEN);

    await captainSays('Drop the shields.');
    expect(chatPosts()).toHaveLength(1);
    expect(noticeText()).toBe(POLICY);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Drop the shields.' }]);
    expect(getConversationState()).toBe('silence_pending');
  });

  it('O-5 a vessel note that answers a spoken turn is a system row and is not spoken', async () => {
    chatAnswers = [ok({ system: true, response: 'Personality set.', thread_id: OPEN })];
    await mount(OPEN, { tts: true });

    await captainSays('/personality formal');
    expect(conversation()).toEqual([
      { role: 'user', text: '/personality formal' },
      { role: 'system', text: 'Personality set.' },
    ]);
    expect(mocks.speakResponse).not.toHaveBeenCalled();
  });

  it('O-6 speech while a turn is unanswered is held and shown, then sent as the next turn', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    expect(said()).toEqual(['one']);
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    expect(chatPosts()[1].history).toEqual([{ role: 'user', text: 'one' }, { role: 'agent', text: 'First answer.' }]);
    expect(heldText()).toBeNull();
  });

  // "two" is said in the first thread and "three" in the other: the controller joins them, so neither thread gets either.
  it.each([
    ['an ordinary chat', {}, false],
    ['an ordinary chat, back in the first thread', {}, true],
    ['a call, named by the threadId prop', { call: true, prop: true }, false],
  ] as Array<[string, { call?: boolean; prop?: boolean }, boolean]>)('O-7 held words said in two threads go to neither, and the notice repeats them [%s]', async (_kind, opts, back) => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    const switchTo = await mount(OPEN, opts);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    await switchTo(DEFAULT_THREAD);
    await captainSays('three');
    expect(heldText()).toBe('Held until the reply ends, then sent: "two three"');
    if (back) await switchTo(OPEN);

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(heldText()).toBeNull();
    expect(noticeText()).toBe('Not sent: you opened another chat while your words waited. You said: "two three"');
    expect(getConversationState()).toBe('silence_pending');
  });

  it('O-8 in a chat with no thread yet, held words go to the thread the first answer names', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(null);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    expect('thread_id' in chatPosts()[0]).toBe(false);

    await settle(pending, ok({ response: 'First answer.', thread_id: 'dm-new' }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    expect(chatPosts()[1].thread_id).toBe('dm-new');
    expect(noticeText()).toBeNull();
  });

  it('O-9 the reply is spoken as a live turn, and speaking over it stops it and sends his words', async () => {
    chatAnswers = [ok({ response: 'A long answer.', emotion: 'happy', thread_id: OPEN })];
    await mount(OPEN, { tts: true });
    await captainSays('Report.');
    expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
    const [text, , speaker, emotion, priority] = mocks.speakResponse.mock.calls[0] as unknown[];
    expect({ text, speaker, emotion, priority })
      .toEqual({ text: 'A long answer.', speaker: AGENT_ID, emotion: 'happy', priority: 'interactive' });

    agentSpeaks();
    voiceFrames(8);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await captainSays('Wait.');
    expect(said()).toEqual(['Report.', 'Wait.']);
  });

  it('O-10 with barge-in off, what is heard during the reply is dropped, and what is said after it is sent', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    await mount(OPEN, { tts: true });
    agentSpeaks();
    voiceFrames(8);
    await captainSays('The agent\'s own words.');
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    expect(chatPosts()).toEqual([]);
    expect(heldText()).toBeNull();

    act(() => { speech.stop(); });
    await captainSays('After the reply.');
    expect(said()).toEqual(['After the reply.']);
  });

  it.each([
    ['a typed draft', false, 'typed draft', `${NOT_SENT} You said: "Crew report"`, 'typed draft'],
    ['an empty composer', false, '', NOT_SENT, 'Crew report'],
    ['a typed draft, in a group call', true, 'typed draft', `${NOT_SENT} You said: "Crew report"`, 'typed draft'],
  ] as Array<[string, boolean, string, string, string]>)('O-11 a room post answered with an error does not lose his words [%s]', async (_kind, call, draft, error, left) => {
    roomAnswer = { status: 500, body: {} };
    await mount(ROOM, { call });
    if (draft) type(draft);

    await captainSays('Crew report');
    expect(roomPosts()).toHaveLength(1);
    expect(screen.getByText(error).textContent).toBe(error);
    expect(composer().value).toBe(left);
  });

  it('O-12 speech holds the release timer, and quiet after it releases the mic and says so', async () => {
    await mount(OPEN, { tts: true });
    await captainSays('Report.');
    expect(chatPosts()).toHaveLength(1);
    agentSpeaks();
    await advance(40_000);
    expect(getConversationState()).toBe('silence_pending');

    act(() => { speech.stop(); });
    await advance(25_000);
    expect(getConversationState()).toBe('silence_pending');
    expect(screen.queryByTestId('bf1025-open-mic-released')).toBeNull();
    await advance(7_000);
    expect(getConversationState()).toBe('inactive');
    expect(screen.getByTestId('bf1025-open-mic-released').textContent).toBe(CUE_TEXT);
  });

  it('O-13 a typed send still disables the composer until its answer', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN);
    type('typed');
    await pressEnter();
    expect(said()).toEqual(['typed']);
    expect(composer().disabled).toBe(true);
    await settle(pending, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(composer().disabled).toBe(false);
  });

  it.each([['an ordinary chat', false], ['a call', true]] as Array<[string, boolean]>)(
    'O-14 words still held when the 180 s bound passes and the answer has not come are named, and the mic is released [%s]',
    async (_kind, call) => {
      const pending = deferred<Answer>();
      chatAnswers = [pending.promise];
      await mount(OPEN, { call });
      await captainSays('one');
      await captainSays('two');
      expect(said()).toEqual(['one']);
      await advance(170_000);
      expect(said()).toEqual(['one']);
      expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
      expect(getConversationState()).toBe('silence_pending');

      await advance(20_000);
      expect(said()).toEqual(['one']);
      expect(heldText()).toBeNull();
      expect(noticeText()).toBe('Not sent: your last message has no answer yet. You said: "two"');
      expect(getConversationState()).toBe('inactive');
      expect(screen.getByTestId('bf1025-open-mic-released').textContent).toBe(CUE_TEXT);

      await settle(pending, ok({ response: 'Late answer.', thread_id: OPEN }));
      expect(rows(OPEN)).toContainEqual({ role: 'agent', text: 'Late answer.' });
      expect(said()).toEqual(['one']);
    },
  );

  it('O-15 the answer to a call turn that comes after the call ended is spoken as narration', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN, { tts: true, call: true });
    await captainSays('Report.');
    expect(said()).toEqual(['Report.']);
    await act(async () => {
      const thread = useStore.getState().chatThreads.get(OPEN)!;
      useStore.getState().setChatThread({ ...thread, metadata: { meeting_active: false } });
      await flush();
    });

    await settle(pending, ok({ response: 'Late answer.', thread_id: OPEN }));
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[4]])).toEqual([['Late answer.', 'narration']]);
  });

  it('O-16 a new voice profile during a call does not drop held words, and the next answer is spoken with it', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN, { call: true });
    await captainSays('one');
    await captainSays('two');
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    voiceProfile = { voice_name: 'new', pitch: 1, rate: 1, volume: 1 };
    await act(async () => {
      window.dispatchEvent(new CustomEvent('voice-profile-updated', { detail: { agentId: AGENT_ID } }));
      await flush();
    });
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    // The second answer carries the new profile: the premise that the tab did load it.
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[1]]))
      .toEqual([['First answer.', undefined], ['Answer.', voiceProfile]]);
  });
});
```

**T290-E1** (M1)

```
<<<<<<< SEARCH
 *  2. Conversation mode missing onAgentReply/onStateChange handlers, so
 *     agent replies silently dropped and controller stuck in
 *     agent_speaking forever.
 */
=======
 *  2. Conversation mode missing onAgentReply/onStateChange handlers, so
 *     agent replies silently dropped and controller stuck in
 *     agent_speaking forever. Since BF-1135 the arm hands each turn to the
 *     composer's send path (submitTranscript), so there is no reply handler
 *     to miss; the two cases that drove onAgentReply are retired. Their
 *     subjects are covered by ProfileChatTab.openMicSend.bf1135 (O-1, O-9)
 *     and ProfileChatTab.audioControl (the ordinary spoken turn).
 */
>>>>>>> REPLACE
```

**T290-E2** (M1)

```
<<<<<<< SEARCH
  it('armConversationMode receives onAgentReply AND onStateChange handlers', async () => {
    localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
    useStore.setState({ voiceEnabled: true });
    render(<ProfileChatTab agentId="a1" />);

    await waitFor(() => expect(mocks.armConversationModeMock).toHaveBeenCalled());
    const opts = (mocks.armConversationModeMock.mock.calls as any[][])[0][0] as any;
    expect(opts).toEqual(
      expect.objectContaining({
        onAgentReply: expect.any(Function),
        onStateChange: expect.any(Function),
      }),
    );
  });

  it('onAgentReply appends message, speaks, and signals completion on TTS end', async () => {
    localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
    localStorage.setItem('hxi_chat_tts_a1', '1');
    useStore.setState({ voiceEnabled: true, agentConversations: new Map() });
    render(<ProfileChatTab agentId="a1" />);

    await waitFor(() => expect(mocks.armConversationModeMock).toHaveBeenCalled());
    const opts = (mocks.armConversationModeMock.mock.calls as any[][])[0][0] as any;
    const onAgentReply = opts.onAgentReply as (text: string) => void;

    const subscribeCountBefore = mocks.onSpeechEventMock.mock.calls.length;
    onAgentReply('Hello, Captain.');

    // 1. Message appended to per-agent conversation.
    await waitFor(() => {
      const conv = useStore.getState().agentConversations.get('a1');
      expect(conv?.messages.some((m) => m.role === 'agent' && m.text === 'Hello, Captain.')).toBe(true);
    });

    // 2. speakResponse invoked with (text, voiceProfile, agentId).
    expect(mocks.speakResponseMock).toHaveBeenCalledTimes(1);
    const [spokenText, , spokenAgentId] = (mocks.speakResponseMock.mock.calls as any[][])[0];
    expect(spokenText).toBe('Hello, Captain.');
    expect(spokenAgentId).toBe('a1');

    // 3. Subscribed to speech events (one new subscription from onAgentReply,
    //    on top of any subscriptions the component made on mount).
    expect(mocks.onSpeechEventMock.mock.calls.length).toBe(subscribeCountBefore + 1);
    const speechListener = (mocks.onSpeechEventMock.mock.calls as any[][])[subscribeCountBefore][0] as (e: any) => void;

    // 4. Driving the matching 'end' event invokes markAgentReplyComplete.
    speechListener({ type: 'end', agent_id: 'a1', utterance: {} });
    expect(mocks.markAgentReplyCompleteMock).toHaveBeenCalledTimes(1);

    // 5. Second turn — onAgentReply works repeatedly.
    onAgentReply('Second turn.');
    await waitFor(() => {
      const conv = useStore.getState().agentConversations.get('a1');
      expect(conv?.messages.filter((m) => m.role === 'agent').length).toBe(2);
    });
    expect(mocks.speakResponseMock).toHaveBeenCalledTimes(2);
  });

  it('onAgentReply with TTS disabled signals completion immediately (no speakResponse)', async () => {
    localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
    localStorage.setItem('hxi_chat_tts_a1', '0');
    useStore.setState({ voiceEnabled: true, agentConversations: new Map() });
    render(<ProfileChatTab agentId="a1" />);

    await waitFor(() => expect(mocks.armConversationModeMock).toHaveBeenCalled());
    const opts = (mocks.armConversationModeMock.mock.calls as any[][])[0][0] as any;
    const onAgentReply = opts.onAgentReply as (text: string) => void;

    const subscribeCountBefore = mocks.onSpeechEventMock.mock.calls.length;
    onAgentReply('Hi.');

    // Message still appended.
    await waitFor(() => {
      const conv = useStore.getState().agentConversations.get('a1');
      expect(conv?.messages.some((m) => m.text === 'Hi.')).toBe(true);
    });

    // TTS not invoked.
    expect(mocks.speakResponseMock).not.toHaveBeenCalled();

    // Completion signaled immediately.
    expect(mocks.markAgentReplyCompleteMock).toHaveBeenCalledTimes(1);

    // No NEW speech event subscription from onAgentReply (we shortcut
    // before subscribing; the component may have mount-time subscriptions).
    expect(mocks.onSpeechEventMock.mock.calls.length).toBe(subscribeCountBefore);
  });
=======
  it('armConversationMode receives submitTranscript AND onStateChange handlers, and no onAgentReply', async () => {
    localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
    useStore.setState({ voiceEnabled: true });
    render(<ProfileChatTab agentId="a1" />);

    await waitFor(() => expect(mocks.armConversationModeMock).toHaveBeenCalled());
    const opts = (mocks.armConversationModeMock.mock.calls as any[][])[0][0] as any;
    expect(opts).toEqual(
      expect.objectContaining({
        submitTranscript: expect.any(Function),
        onStateChange: expect.any(Function),
      }),
    );
    // BF-1135: the reply belongs to the send path, so no turn waits for a completion signal.
    expect(opts.onAgentReply).toBeUndefined();
  });
>>>>>>> REPLACE
```

**T290-E3** (M1)

```
<<<<<<< SEARCH
  disarmConversationModeMock: vi.fn(),
  markAgentReplyCompleteMock: vi.fn(),
  armWhisperSttMock: vi.fn(),
=======
  disarmConversationModeMock: vi.fn(),
  armWhisperSttMock: vi.fn(),
>>>>>>> REPLACE
```

**T290-E4** (M1)

```
<<<<<<< SEARCH
  disarmConversationMode: mocks.disarmConversationModeMock,
  markAgentReplyComplete: mocks.markAgentReplyCompleteMock,
}));
=======
  disarmConversationMode: mocks.disarmConversationModeMock,
}));
>>>>>>> REPLACE
```

**T718-E1** (M1)

```
<<<<<<< SEARCH
 *  So all four speakers now share one CLAIM keyed on role + author + content.
 *  Whichever sees the message first speaks it; the rest fall silent without
 *  needing to know they raced. The transcript watcher is the one that closes
 *  BF-718, because it is the only one that sees a message nobody requested.
 *  The other three are kept because each sees something it cannot: a reply
 *  landing in a thread the Captain navigated away from (BF-671), and the
 *  conversation-mode turn-taking signal (BF-290). A GROUP room still defers to
=======
 *  So all the speakers now share one CLAIM keyed on role + author + content.
 *  Whichever sees the message first speaks it; the rest fall silent without
 *  needing to know they raced. The transcript watcher is the one that closes
 *  BF-718, because it is the only one that sees a message nobody requested.
 *  The send path and the greeting are kept because each sees something it
 *  cannot, such as a reply landing in a thread the Captain navigated away from
 *  (BF-671). The BF-290 callback is gone since BF-1135: a spoken turn uses the
 *  send path, and the open mic reads the speech gate. A GROUP room still defers to
>>>>>>> REPLACE
```

**T718-E2** (M1)

```
<<<<<<< SEARCH
  it('waits for the winning utterance before signalling conversation-mode completion', async () => {
    // The controller's reply can reach onAgentReply after the server already
    // pushed the same text and the transcript spoke it. Staying silent is
    // right. Signalling completion IMMEDIATELY is not: it detaches the
    // barge-in guard and starts the silence timer while the agent is still
    // audibly talking. Completion must track the utterance that actually won.
    localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
    seed({ tts: true });
    await mount();

    await waitFor(() => expect(mocks.armConversationMode).toHaveBeenCalled());
    const [[opts]] = mocks.armConversationMode.mock.calls as unknown as
      Array<[{ onAgentReply: (text: string) => void }]>;

    await serverPushes('the controller and the socket agree');
    expect(spokenTexts().filter((t) => t === 'the controller and the socket agree'))
      .toHaveLength(1);

    mocks.markAgentReplyComplete.mockClear();
    const listenersBefore = mocks.onSpeechEvent.mock.calls.length;
    act(() => { opts.onAgentReply('the controller and the socket agree'); });

    // Silent, and NOT yet complete — it subscribed instead.
    expect(spokenTexts().filter((t) => t === 'the controller and the socket agree'))
      .toHaveLength(1);
    expect(mocks.markAgentReplyComplete).not.toHaveBeenCalled();
    expect(mocks.onSpeechEvent.mock.calls.length).toBe(listenersBefore + 1);

    // The transcript's utterance ends; NOW the controller may advance.
    const [listener] = (mocks.onSpeechEvent.mock.calls as unknown as
      Array<[(e: { type: string; agent_id?: string }) => void]>)[listenersBefore];
    act(() => { listener({ type: 'end', agent_id: AGENT_ID }); });
    expect(mocks.markAgentReplyComplete).toHaveBeenCalledTimes(1);
  });

  it('does not wait for an utterance that never existed', async () => {
    // Losing the claim is NOT proof that someone is speaking. Identical text
    // said earlier in the scope also loses, and then no 'end' ever fires —
    // waiting on one strands the controller in agent_speaking forever, which
    // is worse than the bug being fixed.
    localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
    seed({ tts: true });
    await mount();

    await waitFor(() => expect(mocks.armConversationMode).toHaveBeenCalled());
    const [[opts]] = mocks.armConversationMode.mock.calls as unknown as
      Array<[{ onAgentReply: (text: string) => void }]>;

    // Said once and finished long ago.
    await serverPushes('Acknowledged.');
    act(() => { mocks.fireSpeech({ type: 'end', agent_id: AGENT_ID }); });

    mocks.markAgentReplyComplete.mockClear();
    act(() => { opts.onAgentReply('Acknowledged.'); });

    expect(mocks.markAgentReplyComplete).toHaveBeenCalledTimes(1);
  });

  it('signals conversation-mode completion at once when audio is off', async () => {
    // Nothing will ever emit an 'end', so waiting would strand the controller.
    localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
    seed({ tts: false });
    useStore.setState({ voiceEnabled: false });
    await mount();

    await waitFor(() => expect(mocks.armConversationMode).toHaveBeenCalled());
    const [[opts]] = mocks.armConversationMode.mock.calls as unknown as
      Array<[{ onAgentReply: (text: string) => void }]>;

    mocks.markAgentReplyComplete.mockClear();
    act(() => { opts.onAgentReply('nobody will hear this'); });

    expect(spokenTexts()).not.toContain('nobody will hear this');
    expect(mocks.markAgentReplyComplete).toHaveBeenCalledTimes(1);
  });
});
=======
  it('a reply the socket delivers first closes the open mic\'s echo gate and holds its timer while it plays', async () => {
    // BF-1135: this replaces three cases about the completion signal of the removed `onAgentReply` callback. No turn
    // waits for a signal now, so none can be stranded. What the first case protected (barge-in and the release timer
    // while the winning utterance plays) is read from the speech gate, whichever speaker won the claim.
    localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
    seed({ tts: true });
    await mount();

    await waitFor(() => expect(mocks.armConversationMode).toHaveBeenCalled());
    const arms = mocks.armConversationMode.mock.calls as unknown as
      Array<[{ canListen?: () => boolean; replyActive?: () => boolean }]>;
    const [opts] = arms[arms.length - 1];
    expect(opts.canListen).toBeTypeOf('function');
    expect(opts.replyActive).toBeTypeOf('function');

    await serverPushes('the socket was first');
    expect(spokenTexts().filter((t) => t === 'the socket was first')).toHaveLength(1);
    act(() => { mocks.fireSpeech({ type: 'start', agent_id: AGENT_ID }); });
    expect({ canListen: opts.canListen!(), replyActive: opts.replyActive!() })
      .toEqual({ canListen: false, replyActive: true });
    act(() => { mocks.fireSpeech({ type: 'end', agent_id: AGENT_ID }); });
    expect({ canListen: opts.canListen!(), replyActive: opts.replyActive!() })
      .toEqual({ canListen: true, replyActive: false });
  });
});
>>>>>>> REPLACE
```

**T718-E3** (M1)

```
<<<<<<< SEARCH
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakMeetingReplies: vi.fn(),
=======
  disarmConversationMode: vi.fn(),
  speakMeetingReplies: vi.fn(),
>>>>>>> REPLACE
```

**T718-E4** (M1)

```
<<<<<<< SEARCH
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
=======
  disarmConversationMode: mocks.disarmConversationMode,
}));
>>>>>>> REPLACE
```

**T918 (new file `ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`):** (M1; it replaces the existing file)

```tsx
/** BF-918 (#1626) slice M7: with AD-1071 pipelining on, a reply of several sentences is one reply. The mic gate stays
 *  closed between two of its sentences, and speaking over any of them stops it.
 *
 *  Real ProfileChatTab, conversation controller, barge-in detector, voice.ts and speech arbiter. Doubles only at the
 *  boundaries: fetch (the TTS POST is HELD until the test answers it), the media element, speechSynthesis, and the
 *  microphone / STT / VAD taps.
 *
 *  BF-1135 retired C1 to C14 and C17. They pinned how a conversation-mode reply completed its turn: a completion
 *  listener for each reply and arm, and the set of utterances in flight. Neither exists now: a spoken turn goes through
 *  the send path, and the open mic reads the speech gate. C15 covers what is heard while a reply plays, C16 and C18 the
 *  barge-in.
 */
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';

type PcmHandler = { onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void };

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<PcmHandler>(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: PcmHandler) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { AgentProfilePanel } from '../AgentProfilePanel';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import * as voice from '../../../audio/voice';
import { useMeetingVoice } from '../../../audio/useMeetingVoice';
import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
const GAP_MS = 5000; // ProfileChatTab's PTT_SENTENCE_GAP_MS (not exported)
const TWO = 'First sentence. Second sentence.';

let audios: MediaDouble[] = [];
let held: Array<() => void> = [];
let ttsPosts: string[] = [];
let chats = 0;
let answers: string[] = [];
let events: string[] = [];
let off: () => void = () => {};
/** When true, the media double delivers 'pause' after `pause()` returns. */
let deferPause = false;

class UtteranceDouble {
  rate = 1;
  pitch = 1;
  volume = 1;
  voice: unknown = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}

class MediaDouble {
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  played = false;
  src: string;
  private listeners: Record<string, Array<() => void>> = {};
  constructor(src: string) { this.src = src; audios.push(this); }
  addEventListener(type: string, fn: () => void): void { (this.listeners[type] ??= []).push(fn); }
  emit(type: string): void { for (const fn of this.listeners[type] ?? []) fn(); }
  play(): Promise<void> { this.played = true; this.emit('play'); return Promise.resolve(); }
  /** By default 'pause' fires inside `pause()`. `deferPause` delivers it a microtask later, after the caller has
   *  returned (a browser queues the event). C16 runs both orders, so no case depends on either. */
  pause(): void {
    if (deferPause) {
      void Promise.resolve().then(() => this.emit('pause'));
      return;
    }
    this.emit('pause');
  }
  removeAttribute(): void { this.src = ''; }
  load(): void { /* double */ }
  end(): void { this.emit('ended'); }
}

function respond(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as unknown as Response;
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function arm(): Promise<void> {
  render(<ProfileChatTab agentId="a1" />);
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  expect(hardware.transcripts.size).toBe(1);
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const cb of [...hardware.transcripts]) cb(text); await flush(); });
}

/** Eight loud frames with a speech score: what the AD-760 detector needs to fire. */
async function bargeIn(): Promise<void> {
  await act(async () => {
    for (let i = 0; i < 8; i += 1) {
      for (const handler of [...hardware.pcm]) handler.onFrame?.(LOUD, 16000, 0.95);
    }
    await flush();
  });
}

async function answerSynthesis(): Promise<void> {
  const next = held.shift();
  expect(next).toBeDefined();
  await act(async () => { next?.(); await flush(); });
}

async function endAudio(audio: MediaDouble): Promise<void> {
  await act(async () => { audio.end(); await flush(); });
}

const muted = (): boolean => screen.queryByTestId('mic-indicator-ring-muted') !== null;

async function plays(index: number): Promise<void> {
  await waitFor(() => expect(audios[index]?.played).toBe(true));
}

/** The reply's first sentence is synthesized and plays; the second's POST is made. */
async function firstSentencePlays(): Promise<void> {
  await waitFor(() => expect(ttsPosts).toEqual(['First sentence.']));
  await answerSynthesis();
  await plays(0);
  await waitFor(() => expect(ttsPosts).toEqual(['First sentence.', 'Second sentence.']));
}

beforeEach(() => {
  hardware.transcripts.clear();
  hardware.pcm.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  voice._resetTtsStatusForTests();
  audios = [];
  held = [];
  ttsPosts = [];
  chats = 0;
  answers = [];
  events = [];
  deferPause = false;
  vi.stubGlobal('Audio', MediaDouble);
  vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
  vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: vi.fn(), getVoices: () => [], addEventListener: vi.fn() });
  localStorage.clear();
  localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
  localStorage.setItem('hxi_chat_tts_a1', '1');
  useStore.setState({
    voiceEnabled: true, agentConversations: new Map(), activeProfileThreadId: null, threadIdByAgent: new Map(),
  });
  Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL, options?: RequestInit) => {
    const path = String(url);
    if (path.endsWith('/tts/status')) {
      return respond({ enabled: true, backend: 'piper', sentence_pipelining_enabled: true });
    }
    if (path === '/api/avatars/tts') {
      ttsPosts.push(JSON.parse(String(options?.body)).text);
      return new Promise<Response>((resolve) => {
        held.push(() => resolve(respond({ backend: 'piper', audio_attachment_id: 'a'.repeat(64), visemes: [] })));
      });
    }
    if (path === '/api/agent/a1/chat') {
      chats += 1;
      return respond({ response: answers.shift() ?? 'Another answer.' });
    }
    if (path.endsWith('/chat/history')) return respond({ memories: [] });
    if (path.endsWith('/profile')) return respond({ voiceProfile: null });
    return respond({});
  }));
  off = voice.onSpeechEvent((e) => { events.push(e.type); });
});

afterEach(() => {
  off();
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('BF-918 M7: a pipelined reply is one reply for the mic', () => {
  it('C15 (M7, BF-1135): what is heard during a pipelined reply is dropped until its last sentence ends', async () => {
    answers = [TWO];
    await arm();
    await captainSays('Question.');
    await firstSentencePlays();
    await captainSays('During the first sentence.');
    await endAudio(audios[0]);
    await captainSays('Between the sentences.');
    await answerSynthesis();
    await plays(1);
    await captainSays('During the second sentence.');
    expect(chats).toBe(1);
    await endAudio(audios[1]);
    expect(events).toEqual(['start', 'end', 'start', 'end']);
    await captainSays('After the reply.');
    expect(chats).toBe(2);
  });

  it.each([['inside pause()', false], ['after pause() returns', true]] as Array<[string, boolean]>)(
    'C16 (M7, pause %s): barge-in still stops a pipelined reply after its first sentence',
    async (_order, deferred) => {
      deferPause = deferred;
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays();
      await endAudio(audios[0]);
      await answerSynthesis();
      await plays(1);
      expect(muted()).toBe(true);
      await bargeIn();
      expect(getConversationState()).toBe('silence_pending');
      expect(muted()).toBe(false);
      // The second sentence was stopped, and its 'end' (`final: true`) delivered.
      expect(events).toEqual(['start', 'end', 'start', 'end']);
    },
  );

  it('C18 (M7): a barge-in between two sentences ends the reply, and the next turn goes and is spoken', async () => {
    answers = [TWO, 'Next answer.'];
    await arm();
    await captainSays('Question.');
    await firstSentencePlays();
    await endAudio(audios[0]);
    expect(muted()).toBe(true);
    await bargeIn(); // between the sentences: nothing plays, so no further 'end' comes
    expect(getConversationState()).toBe('silence_pending');
    expect(muted()).toBe(false);
    await answerSynthesis(); // the second sentence's synthesis answers late and is discarded
    await waitFor(() => expect(audios).toHaveLength(2));
    expect(audios[1].played).toBe(false);
    await captainSays('Next question.');
    expect(chats).toBe(2);
    await waitFor(() => expect(ttsPosts).toEqual(['First sentence.', 'Second sentence.', 'Next answer.']));
    await answerSynthesis();
    await plays(2);
    expect(muted()).toBe(true);
    await endAudio(audios[2]);
    expect(events).toEqual(['start', 'end', 'start', 'end']);
    expect(muted()).toBe(false);
  });

  it('C19 (M7, R25): the PTT gate stays closed between two sentences of one reply', async () => {
    answers = [TWO];
    await arm();
    expect(muted()).toBe(false);
    await captainSays('Question.');
    await firstSentencePlays();
    expect(muted()).toBe(true);
    await endAudio(audios[0]);
    // Before M7: false, and a mic press here started a capture that heard the next sentence.
    expect(muted()).toBe(true);
    await answerSynthesis();
    await plays(1);
    expect(muted()).toBe(true);
    await endAudio(audios[1]);
    expect(muted()).toBe(false);
  });

  it('C20 (M7, R25): a stop between two sentences reopens the PTT gate within the gap ceiling', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays();
      await endAudio(audios[0]);
      // Before M7: false (every gap opened the gate).
      expect(muted()).toBe(true);
      // BF-1135: a stop from elsewhere. A barge-in opens the gate at once (C18), so it cannot show the ceiling.
      await act(async () => { voice.stopSpeaking(); await flush(); });
      await answerSynthesis(); // discarded: nothing more of this reply will play
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(GAP_MS - 2000); });
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
      // BF-655's 45 s ceiling alone would still hold it closed here.
      expect(muted()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it('C21 (M7, R25): the gate\'s ceiling follows the sentence that is playing', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays(); // the first sentence's 'start' arms BF-655's 45 s ceiling
      await endAudio(audios[0]);
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(4000); }); // inside the gap ceiling
      expect(muted()).toBe(true);
      await answerSynthesis();
      await plays(1); // the second sentence's 'start' re-arms the 45 s ceiling from here
      // 45.5 s after the first sentence's start, 41.5 s after the second's.
      await act(async () => { await vi.advanceTimersByTimeAsync(41500); });
      expect(muted()).toBe(true);
      await endAudio(audios[1]);
      expect(muted()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([['between two sentences', true], ['while a sentence plays', false]] as Array<[string, boolean]>)(
    'C22 (M7, review round 1): opening another crew member\'s profile %s leaves the new agent\'s mic ungated',
    async (_phase, inGap) => {
      const first: Agent = {
        id: 'a1', agentType: 'scout', callsign: 'First', displayName: 'First', pool: 'scout',
        state: 'active', confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
      };
      useStore.setState({
        agents: new Map([['a1', first], ['a2', { ...first, id: 'a2', callsign: 'Second', displayName: 'Second' }]]),
        activeProfileAgent: 'a1',
        activeProfileThreadId: null,
        activeThreadId: null,
        chatThreads: new Map(),
        threadIdByAgent: new Map(),
      });
      try {
        answers = [TWO];
        render(<AgentProfilePanel />);
        await waitFor(() => expect(getConversationState()).toBe('listening'));
        const composer = screen.getByPlaceholderText('Message...');
        await captainSays('Question.');
        await firstSentencePlays();
        if (inGap) await endAudio(audios[0]);
        expect(muted()).toBe(true);
        act(() => { useStore.getState().openAgentProfile('a2'); });
        await act(async () => { await flush(); });
        // The panel re-points the same composer at a2; it does not remount it.
        expect(screen.getByPlaceholderText('Message...')).toBe(composer);
        // Before A1: still `muted`, with no timer left to open it, because a2's
        // subscription ignores a1's later events. Between two sentences that was M7's
        // regression; during a sentence the base already did it.
        expect(muted()).toBe(false);
        const info = vi.spyOn(console, 'info');
        fireEvent.click(screen.getByTestId('mic-indicator').closest('button')!);
        // BF-1025 S2a (#1959): a press during speech now stops it; a2's view must not take a1's speech for a2's.
        expect(info.mock.calls.some((args) => String(args[0]).includes('mic press for agent a2 stops speech first'))).toBe(false);
      } finally {
        useStore.setState({ activeProfileAgent: null, agents: new Map() });
      }
    },
  );

  it('C23 control (M7, review round 1): a re-render that keeps the agent keeps the gate closed between two sentences', async () => {
    answers = [TWO];
    const surface = render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(getConversationState()).toBe('listening'));
    await captainSays('Question.');
    await firstSentencePlays();
    await endAudio(audios[0]);
    expect(muted()).toBe(true);
    surface.rerender(<ProfileChatTab agentId="a1" threadId="another-thread" />);
    await act(async () => { await flush(); });
    // The gate's effect depends on `agentId` only, so its cleanup did not run.
    expect(muted()).toBe(true);
    await answerSynthesis();
    await plays(1);
    expect(muted()).toBe(true);
    await endAudio(audios[1]);
    expect(muted()).toBe(false);
  });

  it('C24 (M7, review round 1): in a meeting the open mic stays refused until the reply\'s last sentence ends', async () => {
    let submits = 0;
    useStore.setState({ callAudioEnabled: true }); // the meeting voice's own gate
    const meeting = renderHook(() => useMeetingVoice({ meetingActive: true, scopeKey: 'c24', owner: 'c24' }));
    // ProfileChatTab's arm passes this predicate (AD-922's echo gate), with this agent's own TTS beside it.
    const dispose = armConversationMode({
      agentId: 'a1',
      canListen: () => meeting.result.current.speakingAgentId == null,
      submitTranscript: async () => { submits += 1; },
    });
    try {
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      expect(hardware.transcripts.size).toBe(1);
      act(() => { meeting.result.current.speakReplies([{ agent_id: 'a1', text: TWO }]); });
      await firstSentencePlays();
      expect(meeting.result.current.speakingAgentId).toBe('a1');
      await captainSays('Heard during the first sentence.');
      expect(submits).toBe(0);
      await endAudio(audios[0]);
      // Before A1: null (the first sentence's 'end' ended the wait), and the
      // transcript below was submitted while the second sentence played.
      expect(meeting.result.current.speakingAgentId).toBe('a1');
      await answerSynthesis();
      await plays(1);
      await captainSays('Heard during the second sentence.');
      expect(submits).toBe(0);
      await endAudio(audios[1]);
      await waitFor(() => expect(meeting.result.current.speakingAgentId).toBe(null));
      // Control: once the reply is over, the open mic submits.
      await captainSays('The Captain, after the reply.');
      expect(submits).toBe(1);
    } finally {
      dispose();
    }
  });
});
```

**TAC-E1** (M1)

```
<<<<<<< SEARCH
  async function captureOrdinaryReply(
    tts: boolean,
    callAudio: boolean,
  ): Promise<(text: string) => void> {
    const thread = mkThread('one-to-one', ['captain', AGENT_ID]);
    seed(thread, { tts, callAudio, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const current = requireCurrentArm();
    expect(current.index).toBe(armRecords.length - 1);
    return current.opts.onAgentReply!;
  }

  it('ordinary enabled reply subscribes before speech and completes on matching end', async () => {
    const onAgentReply = await captureOrdinaryReply(true, false);
    const subscriptionsBefore = mocks.onSpeechEvent.mock.calls.length;
    const unsubscribe = vi.fn();
    mocks.onSpeechEvent.mockReturnValueOnce(unsubscribe);

    act(() => onAgentReply('Ordinary audible.'));

    expectSpeech('Ordinary audible.');
    expect(mocks.onSpeechEvent.mock.invocationCallOrder[subscriptionsBefore])
      .toBeLessThan(mocks.speakResponse.mock.invocationCallOrder[0]);
    expect(mocks.markAgentReplyComplete).not.toHaveBeenCalled();
    const speechCalls = mocks.onSpeechEvent.mock.calls as unknown[][];
    const listener = speechCalls[subscriptionsBefore][0] as
      ((event: { type: string; agent_id?: string; utterance_id?: number }) => void);
    // BF-767: the 'end' now has to match the utterance, not just the agent.
    // Review round 1: these were fired in ONE act() with only the final count
    // checked, so a bug that completed on the WRONG-agent end would still have
    // left the count at 1 and passed. Each event now gets its own assertion.
    act(() => {
      listener({ type: 'start', agent_id: AGENT_ID, utterance_id: SPOKEN_UTTERANCE_ID });
    });
    expect(mocks.markAgentReplyComplete).not.toHaveBeenCalled();

    act(() => {
      listener({ type: 'end', agent_id: OTHER_AGENT_ID, utterance_id: SPOKEN_UTTERANCE_ID });
    });
    expect(
      mocks.markAgentReplyComplete,
      'a wrong-agent end must not complete this turn',
    ).not.toHaveBeenCalled();
    expect(unsubscribe, 'and must not tear the listener down').not.toHaveBeenCalled();

    act(() => {
      listener({ type: 'end', agent_id: AGENT_ID, utterance_id: SPOKEN_UTTERANCE_ID });
    });
    expect(mocks.markAgentReplyComplete).toHaveBeenCalledTimes(1);
    expect(unsubscribe).toHaveBeenCalledTimes(1);
  });

  it('ordinary disabled reply appends and completes immediately without speech subscription', async () => {
    const onAgentReply = await captureOrdinaryReply(false, true);
    const subscriptionsBefore = mocks.onSpeechEvent.mock.calls.length;

    act(() => onAgentReply('Ordinary silent.'));

    expect(mocks.speakResponse).not.toHaveBeenCalled();
    expect(mocks.onSpeechEvent.mock.calls).toHaveLength(subscriptionsBefore);
    expect(mocks.markAgentReplyComplete).toHaveBeenCalledTimes(1);
  });
=======
  // BF-1135: the ordinary chat's arm hands the turn to the send path, so these two cases replace two that drove the
  // removed `onAgentReply` callback and its completion signal. The network answers "Typed response.".
  async function speakOrdinaryTurn(tts: boolean, callAudio: boolean): Promise<void> {
    const thread = mkThread('one-to-one', ['captain', AGENT_ID]);
    seed(thread, { tts, callAudio, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const current = requireCurrentArm();
    expect(current.index).toBe(armRecords.length - 1);
    await act(async () => {
      await current.opts.submitTranscript?.('Ordinary turn');
      await Promise.resolve();
    });
    await waitFor(() => {
      const messages = useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [];
      expect(messages.map((message) => message.text)).toEqual(['Ordinary turn', 'Typed response.']);
    });
  }

  it('ordinary enabled spoken turn is appended and its reply spoken once, as an interactive turn', async () => {
    await speakOrdinaryTurn(true, false);
    expectSpeech('Typed response.');
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[4]]))
      .toEqual([['Typed response.', 'interactive']]);
  });

  it('ordinary disabled spoken turn is appended and its reply not spoken, whatever the call audio says', async () => {
    await speakOrdinaryTurn(false, true);
    expect(mocks.speakResponse).not.toHaveBeenCalled();
  });
>>>>>>> REPLACE
```

**TAC-E2** (M1)

```
<<<<<<< SEARCH
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const ordinaryOwner = requireCurrentArm();

    act(() => setMeeting(thread.id, true));
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const current = requireCurrentArm();
    expect(current).not.toBe(ordinaryOwner);
    expect(current.index).toBe(armRecords.length - 1);
    expect(current.opts.onAgentReply).toBeUndefined();
=======
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const ordinaryOwner = requireCurrentArm();

    act(() => setMeeting(thread.id, true));
    await waitFor(() => {
      expect(currentArmRecord).not.toBe(ordinaryOwner);
      expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function');
    });
    const current = requireCurrentArm();
    expect(current.index).toBe(armRecords.length - 1);
    expect(current.opts.onAgentReply).toBeUndefined();
>>>>>>> REPLACE
```

**TAC-E3** (M1)

```
<<<<<<< SEARCH
    seed(thread, { tts: true, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const ordinaryOwner = requireCurrentArm();

    act(() => setMeeting(thread.id, true));
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const current = requireCurrentArm();
    expect(current).not.toBe(ordinaryOwner);
    expect(current.index).toBe(armRecords.length - 1);
=======
    seed(thread, { tts: true, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const ordinaryOwner = requireCurrentArm();

    act(() => setMeeting(thread.id, true));
    await waitFor(() => {
      expect(currentArmRecord).not.toBe(ordinaryOwner);
      expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function');
    });
    const current = requireCurrentArm();
    expect(current.index).toBe(armRecords.length - 1);
>>>>>>> REPLACE
```

**TAC-E4** (M1)

```
<<<<<<< SEARCH
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const ownerA = requireCurrentArm();
=======
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const ownerA = requireCurrentArm();
>>>>>>> REPLACE
```

**TAC-E5** (M1)

```
<<<<<<< SEARCH
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const oneToOne = requireCurrentArm().opts.silenceTimeoutMs;

    act(() => setMeeting(thread.id, true));
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
=======
    await waitFor(() => expect(currentArmRecord).not.toBeNull()); // the chat's arm, whatever callbacks it is given
    const chatArm = requireCurrentArm();
    const oneToOne = chatArm.opts.silenceTimeoutMs;

    act(() => setMeeting(thread.id, true));
    await waitFor(() => {
      expect(currentArmRecord).not.toBe(chatArm);
      expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function');
    });
>>>>>>> REPLACE
```

**TAC-E6** (M1)

```
<<<<<<< SEARCH
  // R-UI5 (section 4): a guard (green before and after the change).
  it('the_1_1_non_call_arm_passes_no_replyActive', async () => {
    const thread = mkThread('dm', ['captain', AGENT_ID]);
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.onAgentReply).toBeTypeOf('function'));
    const arm = requireCurrentArm();
    expect(arm.opts.submitTranscript).toBeUndefined();
    expect(arm.opts.replyActive).toBeUndefined();
  });

  // Q1 (section 4): the call arm's submit while a send is pending posts nothing, and posts again once the reply has arrived.
  it('the_call_arm_submit_during_a_pending_send_posts_nothing_and_after_it_posts', async () => {
    const pending = deferred<JsonValue>();
    network.chatJson = pending.promise;
    const thread = mkThread('dm', ['captain', AGENT_ID], true);
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    expect(requireCurrentArm().opts.onAgentReply).toBeUndefined();
    expect(requireCurrentArm().opts.replyActive).toBeTypeOf('function');
    const replyActive = (): boolean => requireCurrentArm().opts.replyActive!();
    const submit = async (text: string): Promise<void> => {
      await act(async () => {
        await requireCurrentArm().opts.submitTranscript?.(text);
=======
  // R-UI5: BF-1025 S1 pinned the opposite (the chat arm passed neither). BF-1135 gives the chat the call's arm.
  it('the_1_1_non_call_arm_passes_submitTranscript_and_replyActive', async () => {
    const thread = mkThread('dm', ['captain', AGENT_ID]);
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    const arm = requireCurrentArm();
    expect(arm.opts.replyActive).toBeTypeOf('function');
    expect(arm.opts.onAgentReply).toBeUndefined();
  });

  // Q1 (section 4): the call arm's submit while a send is pending posts nothing, and posts again once the reply has arrived.
  it('the_call_arm_submit_during_a_pending_send_posts_nothing_and_after_it_posts', async () => {
    const pending = deferred<JsonValue>();
    network.chatJson = pending.promise;
    const thread = mkThread('dm', ['captain', AGENT_ID], true);
    seed(thread, { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
    await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
    expect(requireCurrentArm().opts.onAgentReply).toBeUndefined();
    expect(requireCurrentArm().opts.replyActive).toBeTypeOf('function');
    // BF-1135: the refused words end the arm, so the case keeps its own handle to it.
    const arm = requireCurrentArm();
    const replyActive = (): boolean => arm.opts.replyActive!();
    const submit = async (text: string): Promise<void> => {
      await act(async () => {
        await arm.opts.submitTranscript?.(text);
>>>>>>> REPLACE
```

**TAC-E7** (M1)

```
<<<<<<< SEARCH
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakMeetingReplies: vi.fn(),
=======
  disarmConversationMode: vi.fn(),
  speakMeetingReplies: vi.fn(),
>>>>>>> REPLACE
```

**TAC-E8** (M1)

```
<<<<<<< SEARCH
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
=======
  disarmConversationMode: mocks.disarmConversationMode,
}));
>>>>>>> REPLACE
```

**TF9-E1** (M1)

```
<<<<<<< SEARCH
/** Mounts the 1:1 chat with the open mic armed: in a live call (`meetingActive`) the chat send posts each turn;
 *  outside a call the conversation controller does. `warm` mounts it on the thread `dm`; otherwise with no thread. */
=======
/** Mounts the 1:1 chat with the open mic armed, in a live call (`meetingActive`) or outside one. The chat send posts each
 *  turn in both (BF-1135). `warm` mounts it on the thread `dm`; otherwise with no thread. */
>>>>>>> REPLACE
```

**TF9-E2** (M1)

```
<<<<<<< SEARCH
  // V-O1: the 1:1 open mic outside a call; the turn is posted by the conversation controller (conversationController.ts:660)
=======
  // V-O1: the 1:1 open mic outside a call; since BF-1135 the chat send posts the turn, so its body names the attachments
>>>>>>> REPLACE
```

**TF9-E3** (M1)

```
<<<<<<< SEARCH
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect('attachment_ids' in posts[0].body).toBe(false);
=======
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect(posts[0].body.attachment_ids).toEqual([]);
>>>>>>> REPLACE
```

**TF9-E4** (M1)

```
<<<<<<< SEARCH
  it('V-O2 a refused open-mic turn in a warm thread is shown above the composer, the mic listens again and the next turn clears it', async () => {
    chatAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    await openMic(false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(UNAVAILABLE));
    expect(getConversationState()).toBe('listening');
=======
  it('V-O2 a refused open-mic turn in a warm thread is shown above the composer, the mic keeps hearing and the next turn clears it', async () => {
    chatAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    await openMic(false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(UNAVAILABLE));
    expect(getConversationState()).toBe('silence_pending');
>>>>>>> REPLACE
```

**TF9-E5** (M1)

```
<<<<<<< SEARCH
  // V-O3 (guard): any other non-OK answer returns to listening, and its body is not read
  it('V-O3 an open-mic turn answered 404 adds no notice, leaves its body unread and the mic listens again', async () => {
    chatAnswer = { status: 404, body: { detail: `Agent ${AGENT_ID} not found` } };
    await openMic(false);

    await captainSays('hello');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(1);
    expect(chatResponses).toHaveLength(1);
    expect(getConversationState()).toBe('listening');
    expect(notice()).toBeNull();
    expect(chatResponses[0].json).not.toHaveBeenCalled();
  });
=======
  // V-O3: any other non-OK answer reads as it does for a typed send (BF-1135; before, the controller dropped it unread)
  it('V-O3 an open-mic turn answered 404 adds no notice, shows a reply line as a typed send does and the mic keeps hearing', async () => {
    chatAnswer = { status: 404, body: { detail: `Agent ${AGENT_ID} not found` } };
    await openMic(false);

    await captainSays('hello');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(1);
    expect(chatResponses).toHaveLength(1);
    expect(getConversationState()).toBe('silence_pending');
    expect(notice()).toBeNull();
    expect(conversation()).toEqual([{ role: 'user', text: 'hello' }, { role: 'agent', text: '(no response)' }]);
  });
>>>>>>> REPLACE
```

**TF9-E6** (M1)

```
<<<<<<< SEARCH
  it('V-O4 a refused open-mic turn in a cold chat is shown above the composer and the mic listens again', async () => {
    window.history.replaceState({}, '', '/?token=stale');
    chatAnswer = { status: 401, body: { detail: 'invalid_token' } };
    await openMic(false, false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(REFUSED));
    expect(getConversationState()).toBe('listening');
=======
  it('V-O4 a refused open-mic turn in a cold chat is shown above the composer and the mic keeps hearing', async () => {
    window.history.replaceState({}, '', '/?token=stale');
    chatAnswer = { status: 401, body: { detail: 'invalid_token' } };
    await openMic(false, false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(REFUSED));
    expect(getConversationState()).toBe('silence_pending');
>>>>>>> REPLACE
```

**TF9-E7** (M1)

```
<<<<<<< SEARCH
  // V-F1: the Captain's typed message to f9-host is unanswered when he switches to f9-other and speaks; the route
  // refuses both (the same page, so the same answer), f9-other's first. The older refusal must not take the one slot.
  it('V-F1 an older typed refusal of one agent does not erase the newer open-mic refusal of the agent shown', async () => {
=======
  // V-F1: the Captain's typed message to f9-host is unanswered when he switches to f9-other and speaks; the route
  // refuses both. Since BF-1135 his words to f9-other wait for the first answer, so f9-host's refusal comes first.
  it('V-F1 words to another agent wait for the typed turn, and each refusal is shown for its own agent', async () => {
>>>>>>> REPLACE
```

**TF9-E8** (M1)

```
<<<<<<< SEARCH
      await captainSays('to other');
      expect(chatResponses).toHaveLength(2);
      await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()?.textContent).toBe(REQUIRED);
=======
      await captainSays('to other');
      expect(screen.getByTestId('bf1088-held-utterance').textContent)
        .toBe('Held until the reply ends, then sent: "to other"');
      expect(chatResponses).toHaveLength(1);

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()).toBeNull();

      await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
      await act(async () => { await flush(); });
      expect(chatResponses).toHaveLength(2);
      expect(notice()?.textContent).toBe(REQUIRED);
>>>>>>> REPLACE
```

**TF9-E9** (M1)

```
<<<<<<< SEARCH
  // unanswered when he types to the same agent; the typed send is answered (the lock has cleared), then the spoken
  // turn's older 403 arrives. It must not bring a notice back over the newer, answered turn.
  it('V-F2 an older open-mic refusal that arrives after a newer typed send of the same agent is not shown', async () => {
=======
  // unanswered when he types to the same agent. Since BF-1135 a typed send waits for the spoken turn, so the spoken
  // turn's 403 comes first and is shown; the typed send is then answered (the lock has cleared) and clears it.
  it('V-F2 a message typed while a spoken turn is unanswered waits in the composer, and sending it clears the refusal', async () => {
>>>>>>> REPLACE
```

**TF9-E10** (M1)

```
<<<<<<< SEARCH
      expect(getConversationState()).toBe('submitted');

      sendTyped('typed');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken', 'typed']);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()).toBeNull();

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(getConversationState()).toBe('listening');
      expect(notice()).toBeNull();
=======
      expect(getConversationState()).toBe('silence_pending');

      sendTyped('typed');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken']);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('value', 'typed');
      expect(notice()).toBeNull();

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(notice()?.textContent).toBe(UNAVAILABLE);

      await act(async () => {
        fireEvent.keyDown(screen.getByPlaceholderText('Message...'), { key: 'Enter' });
        await flush();
      });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken', 'typed']);
      expect(notice()).toBeNull();
>>>>>>> REPLACE
```

TF9-E11 is H2's comment.

**TF9-E11** (M1)

```
<<<<<<< SEARCH
  // H2: the 1:1 open mic outside a call, in the warm thread `dm`; the conversation controller posts the arm's history.
  // The rows' text key is not asserted (§9 FU5).
=======
  // H2: the 1:1 open mic outside a call, in the warm thread `dm`. BF-1135 (#2034 F286): the rows carry their text under
  // `text`, the key the vessel reads; before, the controller posted it under `content` and this case did not say so.
>>>>>>> REPLACE
```

**TF9-E12** (M1)

```
<<<<<<< SEARCH
    const history = posts[0].body.history as Array<Record<string, string>>;
    expect(history.map((row) => row.role)).toEqual(['user', 'agent']);
    expect(JSON.stringify(history)).not.toContain(PERSONALITY);
=======
    expect(posts[0].body.history).toEqual([{ role: 'user', text: 'before' }, { role: 'agent', text: 'reply' }]);
>>>>>>> REPLACE
```

TF9-E13 is the fixture comment that names H2.

**TF9-E13** (M1)

```
<<<<<<< SEARCH
    composerDrafts: new Map(), // BF-1111: the composer's draft, which an open-mic transcript writes (H2)
=======
    composerDrafts: new Map(), // BF-1111: the composer's draft; since BF-1135 an open-mic turn leaves it alone (H2)
>>>>>>> REPLACE
```

**TPS-E1** (M1)

```
<<<<<<< SEARCH
  // B8: an ordinary 1:1 chat in conversation mode; one turn and its reply (TTS off, so the reply completes at once).
  it.each([['unset', 1], ['false', 0]] as Array<[string, number]>)(
    'B8 the ordinary chat open mic reads conversation_barge_in_enabled at the arm: a reply logs a chat episode unless it is false [%s]',
    async (setting, episodes) => {
=======
  // B8: an ordinary 1:1 chat in conversation mode; the agent's reply plays and the Captain speaks over it (BF-1135).
  it.each([['unset', 1], ['false', 0]] as Array<[string, number]>)(
    'B8 in an ordinary chat speaking over the reply stops it, unless conversation_barge_in_enabled is false at the arm [%s]',
    async (setting, stops) => {
>>>>>>> REPLACE
```

**TPS-E2** (M1)

```
<<<<<<< SEARCH
      await captainSays('Hello.');
      await advance(1000);
      expect(chatPosts().map((body) => body.message)).toEqual(['Hello.']);
      expect(getConversationState()).toBe('silence_pending');
      const chatLines = bargeInLines()
        .filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=missed frames=0 '));
      expect(chatLines).toHaveLength(episodes);
=======
      agentSpeaks(AGENT_ID);
      expect(muted()).toBe(true);
      voiceFrames(8, LOUD, 0.95);
      expect(mocks.stopSpeaking).toHaveBeenCalledTimes(stops);
      expect(muted()).toBe(stops === 0);
      expect(bargeInLines()).toHaveLength(stops);
      expect(bargeInLines().filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=fired frames=8 ')))
        .toHaveLength(stops);
>>>>>>> REPLACE
```

**TVW-E1** (M1)

```
<<<<<<< SEARCH
    // per-reply in onAgentReply, not at arm time.
=======
    // per-reply in sendText, not at arm time.
>>>>>>> REPLACE
```

**TVW-E2** (M1)

```
<<<<<<< SEARCH
    // PRESENT, not that the array is closed to additions. BF-718 appended
    // `threadId` because onAgentReply now resolves the claim scope, and an
    // exact-array match would have read that correct addition as a regression.
    expect(profileChatSource).toMatch(
      /\[agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey[^\]]*\]/,
    );
=======
    // PRESENT, not that the array is closed to additions. BF-1135 removed
    // `voiceProfile`, `ttsKey`, `threadId` and `speechOwner`: only the removed
    // onAgentReply read them, and a re-arm on a thread change drops held speech.
    expect(profileChatSource).toMatch(
      /\[agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere[^\]]*\]/,
    );
>>>>>>> REPLACE
```

**TBI-E1** (M1)

```
<<<<<<< SEARCH
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=missed frames=0 /);
  });
});
=======
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=missed frames=0 /);
  });
});

describe('BF-1135 (#2034 F286): agentSpeaking(\'chat\')', () => {
  // S13: an arm with submitTranscript, as the 1:1 chat's is; the view reports the reply playing outside a call.
  it('S13 a chat report attaches the detector, and a fire calls onBargeIn once and logs path=chat', () => {
    const chat = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    chat.capture().agentSpeaking('chat');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: chat.bargeIns(), taps: _taps.size, lines: bargeInLines() })
      .toEqual({ bargeIns: 1, taps: 1, lines: [FIRED_LINE.replace('path=call', 'path=chat')] });
  });
});
>>>>>>> REPLACE
```

The blocks of stage `tests`, in full: TP, T918, T290-E1 to T290-E4, T718-E1 to T718-E4, TAC-E1 to TAC-E8, TF9-E1 to TF9-E13, TPS-E1, TPS-E2, TVW-E1, TVW-E2, TBI-E1, and T767 deleted. This list and the line under the test-key table say the same.

## 5. Enumeration

| What | Search (over `ui/src`, outside `__tests__`) | Result |
|---|---|---|
| Importers of the controller | Grep `from '.*conversationController'` | `ProfileChatTab.tsx:44` (values); `useConversationStore.ts:10` (a type) |
| Passers of `historyProvider` | Grep `historyProvider` | `ProfileChatTab.tsx:2535`, `:2621`; the rest is the controller |
| Passers of `onAgentReply`, `onRefused` | Grep the names | `ProfileChatTab.tsx:2644`, `:2635`; the rest is the controller |
| Callers of `markAgentReplyComplete` | Grep `markAgentReplyComplete\(` | `ProfileChatTab.tsx:2679`, `:2689`, `:2718`; the controller's definition (`:758`) |
| Reader of the in-flight set | Grep `speechInFlightRef` in PT | writers `:1509`, `:1924`, `:2465`, `:2767`; the clearing effect `:1765-1767`; one reader, `:2688` |
| Mounts of the tab | Grep `<ProfileChatTab` | `AgentProfilePanel.tsx:879` (no `threadId`), `CompactApp.tsx:255`, `MobileShell.tsx:261` (both pass it) |

**After this change no production caller reaches the controller's own post.** It runs only for an arm without `submitTranscript` (`:656`, `:672`). The tab is the only module that arms the controller, and its one `ArmOptions` object now always has it.

Tests that read `ProfileChatTab.tsx` as text (`?raw`), seven: `voicewave`, `threadTranscript`, `a2ui`, `ad1062`, `ad1075`, `audioControl` (`:82`) and `voice.balancedEnd`. Only `voicewave` pins text this change touches (TVW-E2); `audioControl:1067-1068` pins the absence of text this change does not add.

## 6. Mutation table

28 rows. Each `old` is one line and occurs once in its file at stage `final`, ignoring leading spaces. "(none)" means the line is removed. Rows 7 and 24, 9 and 10, 13 and 14, 16, 17 and 25, 18 and 19, and 21 and 28 change the same line in different ways. The cases named must go red; others may too.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | PT | `        if (send) void send(text, true, true);` | `        if (send) void send(text, true);` | O-2 (both runs) |
| 2 | PT | `    if (!openMic) setInput('');` | `    setInput('');` | O-2 (both runs) |
| 3 | PT | `    if (!openMic) setPendingAttachments([]);` | `    setPendingAttachments([]);` | O-2 (both runs) |
| 4 | PT | `    const turnAttachments = openMic ? [] : pendingAttachments;` | `    const turnAttachments = pendingAttachments;` | O-2 (both runs) |
| 5 | PT | `          disabled={sending && !micTurnPending}` | `          disabled={sending}` | O-2 (both runs) |
| 6 | PT | `    setMicTurnPending(openMic);` | `    setMicTurnPending(true);` | O-13 |
| 7 | PT | `          (openMic && callTurn === null) \|\| isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',` | `          isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',` | O-9 |
| 8 | PT | `      canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,` | `      canListen: () => true,` | O-10, C15 |
| 9 | PT | `      replyActive: () => sendingRef.current \|\| ttsActiveRef.current \|\| speakingAgentIdRef.current != null,` | `      replyActive: () => ttsActiveRef.current \|\| speakingAgentIdRef.current != null,` | O-6 |
| 10 | PT | `      replyActive: () => sendingRef.current \|\| ttsActiveRef.current \|\| speakingAgentIdRef.current != null,` | `      replyActive: () => sendingRef.current \|\| speakingAgentIdRef.current != null,` | O-12 |
| 11 | PT | `      bargeInEnabled,` | `      bargeInEnabled: true,` | O-10, B8 [false] |
| 12 | PT | `      onBargeIn: stopSpeechForBargeIn,` | (none) | O-9, B8 [unset] |
| 13 | PT | `    ? ttsActive && (meetingActive \|\| 'chat')` | `    ? ttsActive` | B8 [unset] |
| 14 | PT | `    ? ttsActive && (meetingActive \|\| 'chat')` | `    ? ttsActive && meetingActive` | O-9, B8 [unset] |
| 15 | PT | `        if (heldThreads.some((id) => id !== transcriptOwnerRef.current.threadId)) {` | `        if (false) {` | O-7 (all three runs) |
| 16 | PT | `        if (text !== null && saidIn !== undefined) heldIn.push(saidIn);` | `        if (text !== null) heldIn.push(saidIn ?? '');` | O-8 |
| 17 | PT | `        if (text !== null && saidIn !== undefined) heldIn.push(saidIn);` | `        if (text !== null && saidIn !== undefined) { heldIn.length = 0; heldIn.push(saidIn); }` | O-7 [an ordinary chat], [a call, named by the threadId prop] |
| 18 | PT | `                + (openMic && draft.text ? ' You said: "' + text + '"' : ''),` | `                + '',` | O-11 [a typed draft] |
| 19 | PT | `                + (openMic && draft.text ? ' You said: "' + text + '"' : ''),` | `                + (openMic ? ' You said: "' + text + '"' : ''),` | O-11 [an empty composer] |
| 20 | PT | `        if (state === 'inactive' && !ending) setOpenMicReleased(true);` | (none) | O-12 |
| 21 | PT | `  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);` | `  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn, activeThreadId]);` | O-7 |
| 22 | PT | `      if (knownThreadId) requestBody.thread_id = knownThreadId;` | (none) | O-1 |
| 23 | CC | `    _attachBargeIn(owner, _agentPlaying === true ? 'call' : _agentPlaying, () => _onCallBargeIn(owner));` | `    _attachBargeIn(owner, _agentPlaying === 'group' ? 'group' : 'call', () => _onCallBargeIn(owner));` | S13, B8 [unset] |
| 24 | PT | `          (openMic && callTurn === null) \|\| isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',` | `          openMic \|\| isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',` | O-15 |
| 25 | PT | `        if (text !== null && saidIn !== undefined) heldIn.push(saidIn);` | `        if (text !== null && saidIn !== undefined && heldIn.length === 0) heldIn.push(saidIn);` | O-7 [an ordinary chat, back in the first thread] |
| 26 | PT | `        setCrewScopeNotice({ agentId: requestAgentId, text: 'Not sent: your last message has no answer yet. You said: "' + text + '"' });` | (none) | O-14 (both runs) |
| 27 | PT | `        disarmConversationMode(); // BF-1135: his next words would meet the same pending answer` | (none) | O-14 (both runs) |
| 28 | PT | `  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);` | `  }, [agentId, micMode, meetingActive, callAudioEnabled, callPlaysElsewhere, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn, voiceProfile]);` | O-16 |

In rows 7, 9, 10, 13, 14 and 24 each `\|` is the table's escape for `|`. The files that hold the killers are TP, T918 (C15), TPS (B8) and TBI (S13). There is no row for `setCallMicOn(meetingActive && …)`: only a 1:1 call reads that flag, so dropping `meetingActive` changes nothing a test can see. If a row survives, report it to the Architect; do not weaken a test.

The campaign runs once, on the reviewed candidate. Record the base tree and the sha256 of both production files.

## 7. Milestones

One Builder delegation for M1 and M2, about 110 tool calls expected. If M1 ends with more than 90 used, stop there and report. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A (7 files on both trees: on the base T767 stands in for TP) | TP, T290, T718, T918, TF9, TVW, TBI |
| B (6) | TAC, TPS, and in `ui/src/components/profile/__tests__/`: `ProfileChatTab.bf1088`, `ProfileChatTab.bf1027`, `ProfileChatTab.callStatus.ad1434`; `ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx` |
| C (11) | in `ui/src/audio/__tests__/`: `conversationController.test.ts`, `.capture.bf1025s2a`, `.group`, `.hangover.bf1025`, `.heldTurn.bf1088`, `.replyHold.bf1025`, `.sttRecovery.bf1029s3`; in `ui/src/__tests__/`: `conversationSttRecovery.bf1029s3`, `IntentSurface.audioRender`; in `ui/src/components/profile/__tests__/`: `ProfileChatTab.pressLease.bf1107`, `ProfileChatTab.callGreeting.bf1023` |
| D (10) | in `ui/src/__tests__/`: `ProfileChatTab.` `ad826`, `bf1022`, `bf1029`, `bf292`, `bf293`, `bf294`, `bf300`, `bf301`; `voiceE2E.preload.bf1029s2`, `voiceE2E.smoke` |
| E (12) | in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `ad1291.e2e`, `bf764`, `crewScope.f264`, `groupReplyIdentity`, `groupsend`, `issue1340.groupUnmount`, `preload.bf1029s2`, `threadTranscript`, `a2ui`, `ad1062`, `ad1075`; `ui/src/audio/__tests__/voice.balancedEnd.test.tsx` |

Each run is guarded: one worker, a 1,024 MB cap and about 290 s. File sizes do not tell the memory a run needs: measure the peaks on the base first, and split a run that nears the cap. `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` and `BridgeFaults.test.tsx` are not run focused.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator, before any change: Runs A to E with the existing files | all pass; record per file the test count and the `not wrapped in act` lines. By static count T290 has 5 tests, T767 3 and TBI 12, and T918 has 28 runs |
| M1 | the Builder reproduces the base counts, then applies stage `tests`; Runs A and B | 42 fail: TP 20 of 22 (O-13 and O-15 pass), T290 1, T718 1, T918 4 (C15, C16 twice, C18), TAC 6 (the two ordinary turns, the two active-call cases, the React cleanup case, R-UI5), TF9 7 (V-O1 to V-O4, V-F1, V-F2, H2), TPS 1 (B8 [unset]), TVW 1, TBI 1 (S13). The rest pass, R-UI3, R-UI4 and Q1 of TAC among them. Do not run `tsc -b` here: S13 uses a type that M2 adds |
| M2 | PT and CC; Runs A to E; `tsc -b` | all pass: TP 22, T290 3, T918 11, TBI 13, T718 its base count minus 2; TAC, TF9, TPS, TVW and Runs C, D, E as on the base. No type error |
| Review | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only), section 10 | |
| Campaign | the orchestrator, section 6 | 28 rows killed |
| M3 | the documents, after merging `origin/main` | ledger check exits 0 |

If a case is red or green against this table, stop and report it with the first failing assertion. Do not change an assertion to fit.

**Commits:** the tests with the production change; then the documents. The next slice (section 9) is not in this contract.

**`not wrapped in act` lines.** Expected: none from TP; T767's lines go with it; T918 at most its base count; every other file its base count. This is by reading. Report a difference; do not silence one.

**Every measurement names its tree** in the Build notes. If main is merged after a check, say which checks are of the earlier tree.

## 8. What does not change

- Press-to-talk, its stop-then-press and its echo guard.
- The call's echo gate with its watchdogs, its barge-in, its 180 s hold bound and release time, the priority of an answer that comes after the call ended (O-15), and the group call's voice.
- The typed send, apart from the code it now shares.
- The conversation controller's states, timers and own post: only a type, the path name in a log line, and comments change.
- The speech arbiter, the speech ledger, wake words and the command surface's open mic.
- The vessel's routes and their request bodies: `sendText` already posts this shape.

**What does change in a call.** The call and the chat share one arm and one send path, so these rules reach calls:

| Change in a call | Before | Case |
|---|---|---|
| a typed draft and an attachment wait for Send | the next spoken turn cleared the draft and took the file | O-2 [a call] |
| the composer takes typing while a spoken turn is unanswered; Enter waits | it was disabled | O-2 [a call] |
| after a room post answered with an error, the draft stays and the error line repeats his words | his words replaced the cleared draft | O-11 [a typed draft, in a group call] |
| held words said in another thread are not sent, and are named | they went to the thread open at that moment, or were dropped by a re-arm | O-7 [a call, named by the threadId prop] |
| another `threadId` prop does not re-arm the mic while both threads have a live call | it re-armed and dropped held words | O-7 [a call, named by the threadId prop] |
| a new voice profile does not re-arm the mic | it re-armed and dropped held words | O-16 |
| words that pass the thread fence and reach the send guard after the 180 s bound with the answer still pending are named, and the mic is released | they vanished, and the mic listened on | O-14 [a call] |

## 9. Follow-ups (not here)

- **The controller's own post is unused** (P3, size: yes), the next slice: `historyProvider`, `onAgentReply`, `onRefused`, `onTranscript`, `markAgentReplyComplete`, the `agent_speaking` state with the branch of `_setState` that attaches a detector for it, `_onVadSpeechStart`'s barge-in, the plain release timer, and the "1:1 path" comments. The shared live detector stays, because the chat and the call both use it: `agentSpeaking`, `_syncCallBargeIn`, `_onCallBargeIn`, `_attachBargeIn` and `_detachBargeIn`. The Python texts that describe barge-in "during agent_speaking" (`src/probos/config.py:510`, `settings/section_registry.py:193`, `docs/development/config-reference.md:128`) are outside this lane.
- **Held words are dropped without a sign** when he selects another crew member or the arm ends (P3, ordinary reach).
- **Two transcripts before one render can both be posted** (P3, rare).
- **The thread fence and the send's destination read the thread at different moments** (P2, injected-only, by reading; found by contract review round 2): the fence compares `transcriptOwnerRef.current`, which the tab writes while it renders (`ProfileChatTab.tsx:1000`), and `sendText` resolves its destination from the store when it runs (`resolveProfileThreadId`, `:2008-2010`). Between a store change of the open thread and the render after it, held words said in the old thread pass the fence and post to the new one. Repair, with the next change to the fence: compare against the same resolution `sendText` uses, and add a case whose handoff falls before the render. Recorded on #2034 after the merge.
- **The TTS watchdogs can clear the tab's own-speech gate before a reply finishes** (P3): 45 s for a start without an expected length, at most 5 min for server speech, or a 5 s sentence gap (`ProfileChatTab.tsx:375-397`). The mic can then accept transcripts only if the meeting-wide speaker gate is also open. Audio still playing can be transcribed as his words. This policy is unchanged in calls; the chat now shares it.
- **A send whose request fails shows no error in a chat that has a thread** (P3, typed and spoken alike, by reading). The catch writes `(communication error)` to the per-agent buffer (`:2299`, `:2479`), and such a chat shows its thread's rows.
- **Repaired here, not a follow-up:** in calls, words handed to `sendText` while an answer was still pending vanished. The guard now names them and releases the mic. A thread mismatch is refused before that guard and keeps the mic armed under rule 5.
- F342 and F350 stay as filed.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. In a 1:1 chat, a group room and a call, each spoken turn that is sent is posted by `sendText`, once, to the thread open when it is sent. `sendText` refuses an open-mic turn only while a send is pending, and then it names the words and releases the mic.
2. The history of a spoken turn is what a typed turn would post at that moment.
3. No open-mic turn clears or sends the composer's text or attachments. The one place that looks at the draft is the recovery after a room post answered with a status that is not OK: it writes his own words into an empty composer, or repeats them beside a typed draft, and leaves the draft's attachments alone. A request that fails with no answer restores nothing, as for a typed send.
4. A typed send behaves as before, including the disabled composer.
5. Words the mic accepted are sent, shown as held, or named in a notice, also past the 180 s bound, apart from the cases listed under Limits.
6. No held utterance goes to a thread other than the one it was said in, also when the held text joins words from two threads, with the limit that the comparison is made as of the tab's last render (section 2, Limits). The exception is words said before the chat had a thread.
7. Fresh transcripts received while `canListen` is false are dropped, with barge-in on or off. Previously accepted held words are not gated again at handoff and follow section 2 rule 9. An enabled detector's fire calls the speech-stop path. The watchdog and meeting-wide gate policies are unchanged, with F342's limitations.
8. No re-arm happens because the open thread, the voice profile or the TTS toggle changed.
9. Nothing in the tab still waits for a speech event to finish a turn, and no reader of the removed in-flight set is left.
10. Each retired test's reason in section 4 is true, and what it protected is covered or can no longer happen.
11. The comments say what the code does, with the conditions of section 2.

## 11. Tracking

- **Build notes:** append to this prompt.
- **DECISIONS.md**, directly under the Era V heading.

**DC-E1** (M3)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1135 -- the 1:1 chat's open mic sends through the composer's own send path (2026-12-25, #2034 F286, F269, F282, F283, F270, F285)
- **The rule.** In conversation mode the profile chat makes one arm for the 1:1 chat and the call, and hands each spoken turn to `sendText`. There is one place that builds a turn's history, names its thread, reads a refusal, recognises a vessel note and speaks the reply.
- **Why.** The conversation controller had a send path of its own, and it drifted: it posted the history under a key the vessel does not read, named no thread, dropped a policy refusal, took a vessel note for the agent's words and posted overlapping turns. Repairing each inside the controller would have kept two paths to hold in step.
- **Speech leaves the composer alone,** in calls too. A typed draft and an attachment wait for Send, and the composer takes typing while a spoken turn is unanswered.
- **Held words belong to the thread they were said in.** The arm reads the open thread from the tab's last render instead of re-arming on a switch, because a re-arm drops held words without a sign. If any part of them was said in a thread other than the one open when they would go, none of them is sent, and the notice repeats them.
- **Words are not dropped at the hold bound.** The thread fence names held words that cannot go to the open thread and leaves the mic armed. Words that pass that fence and reach `sendText` while the previous send is still pending are named and release the mic; in calls those words vanished before. If the previous send has finished, they go as the next turn.
- **Rejected.** Renaming the history key alone; clearing the draft in calls only; a union type for the turn's origin.
- **Later.** The controller's own post has no production caller now. Its removal is a slice of its own, because it rewrites that module's tests.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers of the Build notes. Heading: `**BF-1135 (<date>), #2034 -- in conversation mode the 1:1 chat sends speech as the composer sends typing.**` It must not hold the word `open` in its first 120 characters. Reach: ordinary for F286, F269, F270 and F282; rare for F283; none for F285.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. It regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
- The roadmap gets no row.
- **On #2034 after the merge:** F286, F269, F282, F283, F270 and F285 marked repaired by BF-1135.
  - Under F286 add: his own spoken turns were also missing from the history, the transcript overwrote the composer, and case H2 noted that it did not assert the text key.
  - Under F269 add: speech in a group room without a call went to the host's 1:1 chat.
  - Add one row, marked repaired by BF-1135: in calls, words held past the 180 s bound vanished when the answer was still pending.
  - Then file the five new rows of section 9 (the unused post, the arm's end, two transcripts, the watchdogs, the failed request).

## 12. PR text and checks

- One pull request, one gate. Title: `HXI: in conversation mode the 1:1 chat sends each spoken turn through the composer's own send path`. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In a call, a typed draft and an attached file now wait for Send instead of being cleared or sent by the next spoken turn.
  - Words said during an unanswered turn are held and shown. If they reach the send guard while the previous send is still pending, a line repeats them and the mic switches off, in calls too. Held words from another thread are named without switching the mic off.
- `npx tsc -b` and the whole UI suite on the candidate. Against the base: the same number of test files (one added, one deleted) and 1 test fewer.

**Orchestrator, in Chromium, before the pull request.** The lab tree, made equal to the candidate and proved by hash, then the same probe on the base. A stubbed page. The viewports are 1280 x 800 at `/#desktop` and 390 x 844 with touch at `/` (the mobile shell).

*Harness.* No existing spec drives a spoken turn through the open mic. Use a lab-only spec modelled on `ui/e2e/bf1029-speech-model-status.spec.ts`, with lab copies of its Playwright and Vite configs on another port. It uses `installIssue1369Isolation`, sets `hxi_seen_intro`, and sets the store through `window.__store` as that spec does. None of these files enter the repository.

*How a spoken turn arrives*

1. After the isolation, route `**/src/audio/voiceActivity.ts*` to a stub module that exports `startVoiceActivity`, `stopVoiceActivity` and `subscribePcm`, and keeps its subscribers on `window`.
2. Before conversation mode is armed, import `/src/audio/transformersStt.ts` in the page and call `_setTransformersWorkerOverride` with a fake worker. It records each message. To a `transcribe` it answers `{type:'transcript', captureId, jobId, sequence:1, text, isPartial:false}` and then `{type:'complete', captureId, jobId, sequence:2, outcome:'success'}`. The probe sets `text`.
3. To say something, the probe calls each subscriber's `onSpeechStart(now)`, then `onFrame(new Float32Array(480).fill(0.1), 16000, 0.95)` 20 times, then `onSpeechEnd(now)`, and waits for the pause picked in the mic menu to pass.

*Stubs, answered inside the browser*

| Route | Answer |
|---|---|
| `GET /api/voice/health` | the healthy `transformers` answer of the bf1029 spec |
| `GET /api/avatars/tts/status` | `{"enabled": false, "backend": "browser", "sentence_pipelining_enabled": false}` |
| `speechSynthesis` | installed with `page.evaluate` after the navigation and before Ezri's profile is opened, with `Object.defineProperty` over the isolation's own stub (`_helpers.ts:211-215`): `speak` records the text and fires the utterance's `onstart`; `cancel` counts and fires `onend` for what plays. Not an init script: Playwright leaves the order of several init scripts undefined. A reload removes it, so do not reload after it |
| `POST /api/agent/ezri/chat` | records the body; the probe releases the answer, `{"response": ..., "thread_id": <the posted one>}`. For the refusal, 403 `{"error":"intent_denied","reason":"rbac"}` |
| `POST /api/threads/<room>/messages` | records the body; `per_agent_replies: []` |
| `GET /api/config` | for the barge-in-off row only: the whole of `ui/e2e/fixtures/ad1312s3-config-snapshot.json` with `config.cognitive.conversation_barge_in_enabled` set to `false` |
| threads and messages | Ezri's default thread, a second 1:1 thread, and a room of Ezri and Kira |

Local storage: `hxi_chat_mic_mode_ezri` = `conversation`, `hxi_chat_tts_ezri` = `1`.

No other stub depends on the order of init scripts. The storage keys and `hxi_seen_intro` do not touch what the isolation's script changes, the worker override is set with `page.evaluate`, and the stub module and the answers are routes.

| Check | Must hold, at both widths | A failure reads like |
|---|---|---|
| Premise | after the chat opens: at least one subscriber on the voice tap, the fake worker received `init`, and a first spoken turn makes it receive `transcribe` | the stub did not reach the app: the other rows mean nothing |
| Premise: speech | before the profile is opened, `speechSynthesis.speak` of a probe utterance fires its `onstart`; reset the counts. After the first spoken turn's answer, the stub has recorded that answer's text and fired its `onstart` | a broken harness: the stub is not installed or was overwritten. Repair it; the two barge-in rows below say nothing about the detector |
| Control | a typed message is posted, 1 body | the chat itself does not send |
| Second thread | with the second 1:1 thread open, two spoken turns: 2 bodies, each with that `thread_id`; the second body's `history` holds the first turn and its answer, every row has `text`, no row has `content` | a body without `thread_id`, or rows keyed `content`, is the base's behaviour |
| Shown | both of his turns are in the open transcript, 1 element each | the turn went to another thread |
| Draft | with `typed draft` in the composer and a turn unanswered: the input's value is `typed draft`, it is not disabled, and the element at its centre is that input | the transcript overwrote it, or something covers it |
| Held | a second utterance before the answer: still 1 body, the held line shows the words, its box is inside the viewport and its `scrollWidth` is at most its `clientWidth` plus 1. Within 7 s of the answer's speech ending: 2 bodies, no held line | 2 bodies at once: the hold is not wired |
| Speaking over the reply | with the speech premise held and the own-TTS gate still closed, wait within 6 s for exactly one additional voice-tap subscriber over the pre-reply count (the enabled detector). Only then send 20 loud frames: `cancel` rises by at least 1 and exactly 1 further body is posted | no added tap after the configured-arm and speech premises hold is a detector-wiring failure; frames sent before that tap appeared or after the speech gate reopened are an invalid probe |
| Barge-in off | use a fresh page with the false config route installed before navigation. Before opening Ezri's profile, wait until the settings snapshot holds `conversation_barge_in_enabled === false`; open and arm only then. With the speech premise held, the same frames and words produce 0 new `cancel` calls and 0 new bodies | failure of the snapshot-before-arm premise is a broken harness; after it holds, a new cancel or body violates the barge-in-off contract |
| Room | speech with the room open: 1 body to the room, 0 to Ezri's chat | the host got the room's words |
| Refusal | 403: the notice reads `Policy refused this request (rbac). Nothing was sent.` and its box is inside the viewport | dropped, as on the base |

Record the same rows on the base for contrast. By reading, its bodies have `content` rows and no `thread_id`. If the base shows no such difference, the probe cannot see the change: repair the probe first. **If a row fails on the candidate, stop and report the numbers and a frame to the Architect; add nothing.** The real microphone, real echo cancellation and real speech recognition are not measured in a browser.

**The Captain**, with TTS on for the crew member and the microphone set to Conversation mode, outside a call:

1. **Memory and thread.** Open a chat that is not her default thread. Say something, then ask her about what you just said. Your words and her answers appear in that chat, and she can refer to the first turn.
2. **A draft.** Type a few words, do not send, and speak. The typed words stay, and you can keep typing. Enter sends them once her answer is in.
3. **Talking on.** Speak again before she answers. A line says `Held until the reply ends, then sent:` with your words. They go a few seconds after her reply ends.
4. **Speaking over her.** Speak while she talks. She should stop, and your words go as the next turn. Not measured in a browser with a real microphone: through loudspeakers this depends on the browser's echo cancellation. Please say if she stops by herself, or if her own words come back as yours.
5. **A room.** Open a group chat without starting a call and speak. The words go to the room, and the crew answer in text.
6. **Another chat.** Speak twice, and open her other chat before the first answer. An amber line says `Not sent: you opened another chat while your words waited.` and repeats them.

A refusal now shows as an amber line above the message box, for example `Policy refused this request (…). Nothing was sent.` After the three-minute hold bound, if your held words belong to the open chat and the earlier message is still unanswered when they would be sent, that line repeats them and the mic switches off. Words kept back because you opened another chat are named and leave the mic armed. A note from the vessel shows as a system line and is not spoken in her voice. After about 30 s of quiet the line `Open mic off. Press the mic to turn it back on.` appears, as before.

## 13. Acceptance criteria

- [ ] The cases of section 4 pass; each retired case has its reason in its file or in section 4; no assertion outside the listed blocks changed.
- [ ] M1's failures are the 42 listed, each at the fact it asserts.
- [ ] All 28 campaign rows are killed.
- [ ] Runs C, D and E have the base's test counts and `not wrapped in act` lines.
- [ ] `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] The Chromium table is recorded with its numbers, at both widths, for the base and the candidate.
- [ ] No file outside sections 0 and 4 and the trackers changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-985 (the call arm sends through `sendText`; adopted for the chat), BF-1088 (held turns), BF-1025 (release timer, barge-in in calls), BF-1102 and BF-1111 (the notice slot and the history helper), BF-718 (the speech claim), BF-767 and BF-918 (the completion signal, no longer needed here), AD-1291 (speech priority).

**External.** Not searched: this joins two ProbOS send paths.

**Blind spots**

- The change reaches calls: a typed draft and an attachment are left alone there too. Section 2 and the pull request say so.
- A chat now drops what it hears while the agent speaks. With barge-in off, his words over a reply are lost without a sign, as in a call.
- The mic could listen without end after a failed turn; now the release timer runs. The cue says so.
- Speech in a group room now costs one answer from each member who replies, as typing there does.
- Considered, deferred: a visible sign for words dropped by the echo gate. It would flash on every echo.

## 15. Verified Against Codebase (2026-12-25, tree `8f5b5dc01`)

```
ProfileChatTab.tsx:41, :44     markAgentReplyComplete,  ...  } from '../../audio/conversationController';
ProfileChatTab.tsx:375, :385-388, :397   PTT_TTS_WATCHDOG_MS = 45000; the 300000 cap; PTT_SENTENCE_GAP_MS = 5000
ProfileChatTab.tsx:459         const composerOwner = activeThreadId ? `thread:${activeThreadId}` : `agent:${agentId}`;
ProfileChatTab.tsx:1000        transcriptOwnerRef.current = { agentId, threadId: activeThreadId };
ProfileChatTab.tsx:1025        const speechInFlightRef = useRef(new Set<string>());
ProfileChatTab.tsx:1423        const callSpeech: boolean | 'group' = meetingParticipantIds.length < 2 ? ttsActive : ...
ProfileChatTab.tsx:1816-1824   stopSpeechForBargeIn: stopSpeaking(); openSpeechGate();
ProfileChatTab.tsx:2002        const sendText = useCallback(async (textArg: string, spoken = false) => {
ProfileChatTab.tsx:2032-2036   the history rows: { role, text: m.text }
ProfileChatTab.tsx:2064        setPendingAttachments([]);
ProfileChatTab.tsx:2107        if (_thread && crewParticipantCount >= 2) {      (the room route)
ProfileChatTab.tsx:2337        if (knownThreadId) requestBody.thread_id = knownThreadId;
ProfileChatTab.tsx:2343-2344   policyDenialOf(data); denialNotice(policyDenial)
ProfileChatTab.tsx:2417-2422   data?.system === true: a 'system' row, no speech
ProfileChatTab.tsx:2474        isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',
ProfileChatTab.tsx:2535-2542   the call arm's historyProvider (F285)
ProfileChatTab.tsx:2556-2559   submitTranscript: (text) => send(text, true)
ProfileChatTab.tsx:2625        content: m.text,                                 (F286)
ProfileChatTab.tsx:2629        setInput(text);                                  (the composer overwritten)
ProfileChatTab.tsx:2649        addAgentMessage(armAgentId, 'agent', replyText)  (the reply only)
ProfileChatTab.tsx:2688        the only reader of speechInFlightRef
ProfileChatTab.tsx:3291        disabled={sending}
conversationController.ts:240, :247   REPLY_HOLD_MAX_MS = 180_000; HELD_TURN_QUIET_MS = 4_000
conversationController.ts:324  if (owner.opts.submitTranscript === undefined) return;
conversationController.ts:334  _agentPlaying === 'group' ? 'group' : 'call'
conversationController.ts:638-642     the hold needs submitTranscript
conversationController.ts:673  jsonPost(`/api/agent/${owner.agentId}/chat`, { message: trimmed, history })
conversationController.ts:719  after REPLY_HOLD_MAX_MS _turnPending is false, also with the answer pending
conversationController.ts:743-745     _notifyHeld(owner, null) runs before the held turn is submitted
conversationController.replyHold.bf1025.test.ts:291-316   held words leave at 183 s; the mic stays armed past 391 s
ProfileChatTab.tsx:2005        sendText returns without a word while `sending`
ProfileChatTab.tsx:2295-2304   a room request that fails: no restore, his row stays
ProfileChatTab.tsx:2321        callTurn = beginTurn(...) only for a turn sent in a live 1:1 call
useMeetingVoice.ts:186         const stopReplies = useCallback(...)
voice.ts:1208                  the browser voice's 'start' carries no expected_ms
playwright-core/types/types.d.ts:308-311   the order of several init scripts is not defined
conversationController.ts:789-811     the release timer's looks
useStore.ts:586-591            interface ComposerDraft { text; attachments; pendingUploads; error }
crewScopeFetch.ts:73-79        crewScopeRefusal
policyDenial.ts:33, :47        'intent_denied'; "Policy refused this request (...). Nothing was sent."
staggerReplies.ts:43-47        first reply 5 s, typing at most 9 s (O-3 advances 20 s)
config/system.yaml:74-75       conversation_silence_timeout_ms: 30000; conversation_barge_in_enabled: true
src/probos/routers/agents.py:3117     get_or_create_default_for_agent
src/probos/routers/agents.py:3714     req.history[-10:]
src/probos/cognitive/cognitive_agent.py:11384   entry.get("text", "")
src/probos/api.py:233          "error": "intent_denied"
```

### Absence Verified

```
CLAIM: no production module but ProfileChatTab arms the controller or passes its reply options
RUN:   grep over ui/src, __tests__ excluded:
       from '.*conversationController'|historyProvider|onAgentReply|onRefused|markAgentReplyComplete\(
FOUND: conversationController.ts itself; ProfileChatTab.tsx; useConversationStore.ts:10 (import type)
CLAIM: no test outside section 4 pins a line this change removes
RUN:   grep over ui/**/__tests__ and ui/e2e:
       AD-985: meeting|AD-747/BF-290|speechInFlightRef|speechKeyFor|sendTextRef|four speakers|disabled=\{sending\}
FOUND: bf718:20 (T718-E1); voicewave:53, :57 (still true); groupReplyIdentity and threadTranscript use
       speechKeyFor from profileTranscript, which is unchanged
CLAIM: no page of docs/architecture describes the chat's open mic
RUN:   grep -i 'open mic|conversation mode|conversationController' docs/architecture
FOUND: no match
CLAIM: the #1990 batch changes none of this batch's files
RUN:   from the repository root: git diff --stat b4e96d1c6 HEAD -- ui/src/components/profile/ProfileChatTab.tsx
       ui/src/audio/conversationController.ts ui/src/__tests__ ui/src/audio/__tests__ ui/src/components/profile/__tests__
FOUND: ui/src/__tests__/CompactApp.hearing.test.tsx and ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx.
       Both belong to the #1990 batch and neither is in this one, so the claim stands
CLAIM: no kept test gives the tab a new stopReplies on each render
RUN:   grep stopReplies over ui/src
FOUND: useMeetingVoice.ts and its own test; ProfileChatTab.tsx:1404; pressStop.bf1025s2a:218 (one hoisted mock). The
       other fixtures leave it out, so it is undefined on every render
CLAIM: BF-1135 is not in the trackers
RUN:   grep -c -E "BF-1135" DECISIONS.md PROGRESS.md docs/development/roadmap.md
FOUND: 0, 0, 0
NOT CHECKED: no test, type check, build or browser was run by the Architect. Every count and every "red on the
       base" in this contract is by reading.
```

## Build notes

Drafted on 2026-12-25 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1135-the-chat-open-mic-sends-through-the-composer-20261225` in the work tree `D:\ProbOS-worktrees\speech-hxi-f148`, over main `d679306bda64e5ef38d645ae3523419f8e047a9d` (`ui/` tree `15f38dcf45c768178436d9c1752e963c425e8886`). One change, **BF-1135**, for #2034 (F286, F269, F282, F283, F270, F285): in conversation mode the 1:1 chat sends each spoken turn through the composer's own send path. Counts are the contract's sections 4 and 6; every figure below is a measurement with its label, and each measurement names its tree or its run.

### What was built

- The contract `prompts/bf-1135-the-chat-open-mic-sends-through-the-composer.md`, committed in two revisions ahead of the code's commit: `dc99f9937` (revision 2, after the first review round and the Architect's revision 1) and `aa97cf7de` (revision 3, after the review of the built candidate; 3,428 lines). Its blocks, checked by `tools\check_blocks_bf1135.py` (`--expect-prod 35 --expect-tests 34 --expect-newfiles 2`, exit 0): 34 production patches (PT-E1 to PT-E26 in `ProfileChatTab.tsx`, CC-E1 to CC-E8 in `conversationController.ts`) and the DECISIONS entry DC-E1, which make 35; 34 test-file edits (28 in revision 2, six added in revision 3); two whole test-file bodies; and one deleted test file, which is no block. That is 71 blocks, each applied once, and its 28 mutation rows hold.
- **The change, in the contract's words.** The tab makes one arm for the 1:1 chat and the call, and its `submitTranscript` calls `sendText(text, true, true)`; the third argument marks a turn the open mic heard. So each spoken turn is built by the one place that builds a typed turn's history: the history goes under `text` (the key the vessel reads), the post names the open thread's id, a policy refusal (`403 intent_denied`) is shown, and a vessel note (`system: true`) is not taken for the agent's words. Overlap is held: words heard while a turn is unanswered are held, shown and sent as the next turn, and they belong to the thread they were said in (the thread fence: if any part of them was said in another thread, none is sent, the notice repeats them and the mic stays armed). A spoken turn leaves the composer's draft and attachments alone, in calls too: it posts `attachment_ids: []`, and a typed draft and an attached file wait for Send. In a group room outside a call, speech goes to the room. The reply to a spoken turn sent outside a call is spoken as `'interactive'` and carries the answer's emotion. The echo gate (`canListen`) and the barge-in are the call's; the 1:1 chat's barge-in episode logs `path=chat`. The set of utterances in flight (`speechInFlightRef`) had one reader, the removed chat arm, so it is removed.
- **What changes in calls** (contract section 8, seven rows): the draft and attachments wait for Send; the composer takes typing while a spoken turn is unanswered; a room post answered with an error leaves the draft and repeats his words in the error line; held words from another thread are named, not sent; another `threadId` prop or voice profile does not re-arm the mic; and words reaching the send guard past the 180 s bound with the answer pending are named and release the mic (they vanished before). At rest nothing changes.
- **Tests.** The new file `ProfileChatTab.openMicSend.bf1135.test.tsx` (22 test runs: 16 `it` lines and four `it.each` of 2, 3, 3 and 2 rows); the replaced `ProfileChatTab.bf918.test.tsx` (28 runs -> 11); the deleted `ProfileChatTab.bf767.test.tsx` (3 runs); and edits to the existing files `bf290`, `bf718`, `bargeIn.bf1025s2b2`, `crewScope.f9`, `voicewave`, `audioControl` and `pressStop.bf1025s2a`. In all, 23 new test runs and 24 retired with their reasons (the contract's section 4), net -1 run.
- **The Builders' files equal the Architect's.** The nine test files of M1 equal stage `tests` of the oracle, verified by the orchestrator with `tools\verify_stage.py` before it read the Builder's report, the deleted file is absent and both production files were at their base hashes. The changed files of the candidate are the contract's blocks applied byte for byte, each equal by sha256 to the Architect's emitted file (oracle `hxi\oracle-bf1135-r3\hashes.json`, whose stages differ from revision 2's oracle only in `bf290`, `bf718`, `audioControl`, `ProfileChatTab.tsx`, `conversationController.ts` and `DECISIONS.md`). Builders (all `claude-sonnet-5.5`): M1 `6b58eb43-8912-4ab3-bf56-1f0a64cf84d6` (22.7 minutes, about 100 tool calls), M2 `30b210d4-75ab-4f42-818f-df92ede97024` (launched about 20:20Z: the production blocks), and the repair Builder `beb0ba58-21d4-4226-abc6-d0a1cdcd83d4` (reasoning effort high, launched 21:07:50Z, file edits only). The probe author `575c2d6e-62e3-48ab-99ec-c3e639cfb573` wrote the Chromium probe in the lab tree (`e2e\bf1135-probe.spec.ts`, 1,195 lines, nine tests, with two config files; copies in `hxi\bf1135-probe\`) and ran nothing; the probe is not a repository file.
- Not changed, as the contract's section 8 lists: press-to-talk, the call's echo gate with its watchdogs, bound and release time, the typed send (apart from the code it now shares), the controller's states, timers and own post (only a type, a log line's path name and comments change), and the vessel's routes. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`.

### Red first (M1) and the focused set (M2)

Every Vitest run went through the guarded wrapper (one worker, a tree cap and a file and time limit), counts read by `tools\vitest_counts.py`. **The base** (the new work tree's base, `tools\run_bf1135_runs.ps1`, 19:47 to 19:50Z, all exit 0, `killed=no`; window note on #2173 `8074938315`; `not wrapped in act` lines in brackets where there are any):

| Run | Files, tests, time, peak | Per file |
|---|---|---|
| A | 7 files, 104 tests, 30.0 s, 517 MB | `bf290` 5 (5), `bargeIn.bf1025s2b2` 12, `bf718` 30, `bf767` 3, `bf918` 28 (22), `crewScope.f9` 15, `voicewave` 11 |
| B | 6 files, 145 tests, 22.2 s, 469 MB | `conversationWiring` 7 (4), `audioControl` 46, `bf1027` 23, `bf1088` 4, `callStatus.ad1434` 16, `pressStop.bf1025s2a` 49 |
| C | 11 files, 167 tests, 23.5 s, 445 MB | `IntentSurface.audioRender` 25, `conversationSttRecovery.bf1029s3` 1, controller `capture.bf1025s2a` 7, controller `group` 6, `hangover.bf1025` 11, `heldTurn.bf1088` 16, `replyHold.bf1025` 10, `sttRecovery.bf1029s3` 14, `conversationController` 59, `callGreeting.bf1023` 8, `pressLease.bf1107` 10 (no act lines) |
| D | 10 files, 84 tests, 27.0 s, 431 MB | `ad826` 5 (6), `bf1022` 4, `bf1029` 11, `bf292` 10 (55), `bf293` 4 (8), `bf294` 4, `bf300` 5, `bf301` 24 (3), `voiceE2E.preload.bf1029s2` 3, `voiceE2E.smoke` 14 |
| E | 12 files, 210 tests, 28.2 s, 441 MB | `voice.balancedEnd` 10, `a2ui` 14, `ad1062` 12, `ad1075` 7, `ad1291.e2e` 3, `bf764` 12, `crewScope.f264` 10 (1), `groupReplyIdentity` 25, `groupsend` 12, `issue1340.groupUnmount` 4, `preload.bf1029s2` 9, `threadTranscript` 92 |

The contract's static counts hold on the base (`bf290` 5, `bf767` 3, `bf918` 28). The runs took 22 to 30 s each, not the 290 s the contract plans for.

**M1** (the nine test files of stage `tests` on the base's production code; runs `bf1135-m1-a`, 24.5 s, peak 450 MB, and `bf1135-m1-b`, 32.4 s, peak 462 MB, 20:11 to 20:14Z, exit 1 as expected; counts re-derived by the orchestrator from the logs). Run A: 35 failed and 68 passed, 103 tests. Run B: 7 failed and 138 passed, 145 tests. **42 failures, exactly the oracle's**, each failing at the fact it asserts and not at a premise (the Builder listed the first failing assertion of each; every assertion before it passed). By file:

| File | Red | What the first failing assertion shows |
|---|---|---|
| `ProfileChatTab.openMicSend.bf1135` (new) | 20 of 22 | no `thread_id` in the first body; `attachment_ids` `[]` -> `undefined` (a chat) and the attached file's id (a call); room posts empty; no notice for a refusal; a vessel note kept as the agent's words; overlapping turns both posted; held words in the wrong thread or without the fence's notice; `emotion` lost; the controller's own post still made |
| `bf918` (replaced) | 4 of 11 | `chats` 1 -> 4; `silence_pending` -> `listening` (three cases) |
| `crewScope.f9` | 7 of 15 | `attachment_ids` `[]` -> `undefined`; `silence_pending` -> `listening` or `submitted`; the held-utterance element not found; history rows under `content`, not `text` |
| `audioControl` | 6 of 46 | the arm record's `submitTranscript` is `undefined` (two ordinary turns, two active calls, the cleanup case, R-UI5) |
| `bf290`, `bargeIn`, `bf718`, `voicewave`, `pressStop` | 1 each (5) | `submitTranscript` missing from the arm's options; `path=call` instead of `path=chat`; `canListen` undefined; the arm-effect dependency array without `callPlaysElsewhere`; `stopSpeaking` called 0 times |

R-UI3, R-UI4, Q1, TP O-13 and O-15 and B8 [false] pass on the base as guards, and `bf1088`, `bf1027`, `callStatus` and `conversationWiring` pass unchanged. Test counts after M1: new file 22, `bf918` 11, `bf290` 3, `bf718` 28, `bargeIn` 13, `crewScope.f9` 15, `voicewave` 11, `audioControl` 46, `pressStop` 49. The full list of the 42 with their first failing assertions is in `hxi\m1-red-bf1135.md`.

**M2 on the repaired candidate** (the orchestrator's guarded runs `bf1135-m2f`, 21:25 to 21:31Z, all exit 0, `killed=no`, after the review's repair): Run A 103 passed (24.3 s, peak 432 MB), Run B 145 (22.6 s, 458 MB), Run C 167 (23.3 s, 454 MB), Run D 84 (26.9 s, 427 MB), Run E 210 (28.5 s, 430 MB); 0 failed in all five. The 42 red cases of M1 are green, and the contract's counts (103, 145, 167, 84, 210) hold. The M1 Builder's own runs are `bf1135-m1-a` and `bf1135-m1-b` above.

**`not wrapped in act` lines** (per file, from the logs, candidate against base): the new file 0, `bf290` 2 (base 5), `bf918` 22 (22), `crewScope.f9` 0 (0; the 3 lines of the red run are gone), `conversationWiring` 4 (4), `ad826` 6 (6), `bf293` 8 (8), `bf301` 3 (3), `crewScope.f264` 1 (1), and **`bf292` 59 against 55 on the base: 4 more**. That difference is deterministic (three runs each on the candidate and on the base tree, 59 and 55 every time). By test (`tools\act_by_test.py`) it is +1 in each of the four tests of `bf292` that send (the browser-SR transcript, the whisperStt fallback, the `sending=true` guard and the pending attachments) and none in the fifth, all the same warning text about `ProfileChatTab`. The cause is not isolated: the candidate adds the state update `setMicTurnPending(openMic)` to every send, which is consistent with it but unproven. **The contract's by-reading expectation "every other file at most its base count" was wrong for this file.** It is a test-hygiene count, not a failure, and nothing was silenced.

### Campaign of record

The orchestrator's runner `tools\run_rows_bf1135.py` (a row counts as killed only when each case its cell names fails; it adds `inst` pairs for the instances of an `it.each`), spec `hxi\rows-bf1135.json`, 28 rows, one guarded run per row on the reviewed candidate, after the whole UI suite because it mutates the production files on disk. A dry run before it read the 28 rows, found every `old` text once, found each killer token and title, and the hashes were equal. The campaign starts with a baseline run of the four test files, which must pass. The table of the rows is below.

The campaign ran in two chunks because the host was shared with another lane's gate (rows 1 to 14: 21:58 to 22:02Z; rows 15 to 28: 23:17 to 23:21Z), each chunk opening with its own baseline of the four test files (95 passed of 95 each time, 17.1 s and 24.5 s, peaks 504 and 476 MB). **All 28 rows were killed, each by every case its cell names; 30 runs, 0 restore failures, no run not as expected** (the production file of each row was restored and hash-checked after its run, and the staged tree is unchanged: `git write-tree` is `1cc60fd8e10b495b7effb08ce9de8248ee08b80d` before and after). Highest peak of a row: 495 MB. `tools\campaign_table_bf1135.py` checked the table against the spec: 0 problems.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (rows 1 to 14) | none (baseline: the four test files of the campaign) | none | 95 passed (95) | none |
| 1 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both runs) | 7 failed, 15 passed (22) | O-11, O-14, **O-2**, O-9 |
| 2 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both runs) | 4 failed, 18 passed (22) | O-11, **O-2** |
| 3 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both runs) | 2 failed, 20 passed (22) | **O-2** |
| 4 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both runs) | 2 failed, 20 passed (22) | **O-2** |
| 5 | `ui/src/components/profile/ProfileChatTab.tsx` | O-2 (both runs) | 2 failed, 20 passed (22) | **O-2** |
| 6 | `ui/src/components/profile/ProfileChatTab.tsx` | O-13 | 1 failed, 21 passed (22) | **O-13** |
| 7 | `ui/src/components/profile/ProfileChatTab.tsx` | O-9 | 1 failed, 21 passed (22) | **O-9** |
| 8 | `ui/src/components/profile/ProfileChatTab.tsx` | O-10, C15 | 2 failed, 31 passed (33) | **C15**, **O-10** |
| 9 | `ui/src/components/profile/ProfileChatTab.tsx` | O-6 | 8 failed, 14 passed (22) | O-14, O-16, **O-6**, O-7, O-8 |
| 10 | `ui/src/components/profile/ProfileChatTab.tsx` | O-12 | 1 failed, 21 passed (22) | **O-12** |
| 11 | `ui/src/components/profile/ProfileChatTab.tsx` | O-10, B8 [false] | 4 failed, 67 passed (71) | B5, **B8 [false]**, G2, **O-10** |
| 12 | `ui/src/components/profile/ProfileChatTab.tsx` | O-9, B8 [unset] | 10 failed, 61 passed (71) | B1, B3, B4, B7, **B8 [unset]**, G1, G3, G4, G5, **O-9** |
| 13 | `ui/src/components/profile/ProfileChatTab.tsx` | B8 [unset] | 1 failed, 48 passed (49) | **B8 [unset]** |
| 14 | `ui/src/components/profile/ProfileChatTab.tsx` | O-9, B8 [unset] | 2 failed, 69 passed (71) | **B8 [unset]**, **O-9** |
| BASE (rows 15 to 28) | none (baseline: the four test files of the campaign) | none | 95 passed (95) | none |
| 15 | `ui/src/components/profile/ProfileChatTab.tsx` | O-7 (all three runs) | 3 failed, 19 passed (22) | **O-7** |
| 16 | `ui/src/components/profile/ProfileChatTab.tsx` | O-8 | 1 failed, 21 passed (22) | **O-8** |
| 17 | `ui/src/components/profile/ProfileChatTab.tsx` | O-7 [an ordinary chat], [a call, named by the threadId prop] | 2 failed, 20 passed (22) | **O-7 [a call, named by the threadId prop]**, **O-7 [an ordinary chat]** |
| 18 | `ui/src/components/profile/ProfileChatTab.tsx` | O-11 [a typed draft] | 2 failed, 20 passed (22) | O-11, **O-11 [a typed draft]** |
| 19 | `ui/src/components/profile/ProfileChatTab.tsx` | O-11 [an empty composer] | 1 failed, 21 passed (22) | **O-11 [an empty composer]** |
| 20 | `ui/src/components/profile/ProfileChatTab.tsx` | O-12 | 3 failed, 19 passed (22) | **O-12**, O-14 |
| 21 | `ui/src/components/profile/ProfileChatTab.tsx` | O-7 | 4 failed, 18 passed (22) | **O-7**, O-8 |
| 22 | `ui/src/components/profile/ProfileChatTab.tsx` | O-1 | 2 failed, 20 passed (22) | **O-1**, O-8 |
| 23 | `ui/src/audio/conversationController.ts` | S13, B8 [unset] | 2 failed, 60 passed (62) | **B8 [unset]**, **S13** |
| 24 | `ui/src/components/profile/ProfileChatTab.tsx` | O-15 | 1 failed, 21 passed (22) | **O-15** |
| 25 | `ui/src/components/profile/ProfileChatTab.tsx` | O-7 [an ordinary chat, back in the first thread] | 1 failed, 21 passed (22) | **O-7 [an ordinary chat, back in the first thread]** |
| 26 | `ui/src/components/profile/ProfileChatTab.tsx` | O-14 (both runs) | 2 failed, 20 passed (22) | **O-14** |
| 27 | `ui/src/components/profile/ProfileChatTab.tsx` | O-14 (both runs) | 2 failed, 20 passed (22) | **O-14** |
| 28 | `ui/src/components/profile/ProfileChatTab.tsx` | O-16 | 1 failed, 21 passed (22) | **O-16** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (guarded, `tools\tsc_guarded.ps1 -Milestone bf1135-m2`, 21:31Z, on the repaired candidate): exit 0 in 23.6 s, peak 1,423 MB, no diagnostic.

592 files and 7,184 tests passed with 1 skipped (7,185 in all), in two shards of one worker each (296 files and 3,701 tests in 758 s; 296 files, 3,483 tests and 1 skipped in 643 s; 21:32 to 21:56Z) on the staged candidate (the tree `1cc60fd8e10b495b7effb08ce9de8248ee08b80d`), with the live archive file unchanged: the same number of files as the base (one added, one deleted) and one test fewer, as the contract predicts (the base's 592 files and 7,185 passed with 1 skipped are BF-1133's whole-suite counts on the merged tree, not run again).

**The browser (Chromium 148.0.7778.96, Playwright 1.60.0, the orchestrator's runs).** The lab tree `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui` (a UI-only copy with its own `node_modules`) was made equal to the tree under test and proved by the SHA1 of every file (`tools\sync_lab_src_only.ps1`): the base (the `ui/` tree `15f38dcf45c768178436d9c1752e963c425e8886`, read from the BF-1133 work tree, whose `ui/` tree equals main's: 989 `src` files) for the base run, and the candidate (989 `src` files) for the candidate runs. The lab's `e2e` folder equals the candidate's `e2e` (51 files, compared by SHA1 at 22:47Z) plus the two lab probes, `bf1133-probe.spec.ts` and `bf1135-probe.spec.ts` (53 files in all). **Each run also records the SHA-256 of the two production files it ran against** (`treeIdentity` in every JSON): candidate `ProfileChatTab.tsx` `49D89CB1458A742D314CBDD6136CFC83E728C7488E540FF788A9315AE8D54174` and `conversationController.ts` `6438579C7B82F1B5B3A0DA80EF36FDBEE7D0D60CFE899517331AD27E21916071` (the Architect's emitted files), base `E386B6AE9CE6...` and `BB4CF85576CD...` (the base's files). The probe `e2e\bf1135-probe.spec.ts` (1,427 lines, sha256 `CAA34425AE0B1FD1A453D2CD2D45AC0FBC2659CD2E05829E0158925D3B559F13`, with `playwright.bf1135probe.config.ts` and `vite.bf1135probe.config.ts`; copies in `hxi\bf1135-probe\`) is a lab file and not part of the pull request. It runs the nine rows of the contract's section 12 at two projects: `d1280` (1280 x 800, the full App at `/#desktop`) and `m390` (390 x 844 with touch, the mobile shell at `/`, the chat opened by `#view=crew&agent=ezri` or `#view=room&thread=<id>`). Every `/api` answer is a stub inside the browser (the contract's table); `voiceActivity.ts` is replaced by a route that keeps the tap's subscribers on `window`; the speech module gets a fake worker (`_setTransformersWorkerOverride`) that answers `init` with `ready` and each `transcribe` with a transcript and a complete; `speechSynthesis` is replaced after the navigation (not an init script, no reload after it). A spoken turn is `onSpeechStart`, 20 loud frames and `onSpeechEnd` through each subscriber, then the 1,000 ms pause picked in the mic menu (the menu must work: the probe has no fallback). Premises are hard; product rows are `expect.soft`, and the hygiene row requires that nothing was denied or let through and the page raised no error.

**The probe was reviewed before its first run** (a fresh read-only `Diff Reviewer` on `gpt-6.1-sol`, about 20 minutes, `Size findings: 0`): verdict "not ready for a scarce Chromium run", eight findings about the probe and none about the product, all repaired before it ran (the detector row could pass without the detector, because on the base `onSpeechStart` itself stops speech; the 6 s and 7 s limits were recorded, not judged; no fail-fast and no 10-minute bound; a silent fallback in the pause premise; label checking and tree identity; the output folder escaped `PROBE_OUT`; the PWA assets outside the isolation's allow list; the speech premise counted `speak`, not the delivered `onstart`). **Runs** (one process at a time through `tools\playwright_beside.ps1`, sampled, stopped above 3,800 MB; the slot windows on #2173 are START `8078289170`, END and START `8078305345`, `8078365051`, `8078544213` and END `8078562001`; from 23:10Z the host was released by the main lane's END note `8078694689`): candidate run 1 (23:01:56Z, 16 s, exit 1): its first test passed its premise and measured the first spoken turn, and the run stopped at its first failure (`maxFailures` 1 on a candidate label), a hygiene row: `POST /api/audio/tts-playback` was denied, a fixture gap of the probe (the app's playback signal, `ttsPlaybackSignal.ts:27`) that a probe route now answers with a 200 (its bodies are recorded, not judged); **candidate run 2** (23:11:08Z to 23:12:52Z, 103 s, peak 2,203 MB, exit 0): **18 of 18 passed, no failed verdict, nothing denied or let through in any test, no browser error**; **base run** (23:13:52Z to 23:16:13Z, 141 s, peak 2,191 MB, exit 1): **the four premise and control rows pass and the other 14 fail by design**, each at the fact it asserts (the table).

| Check (section 12) | Candidate, 1280 x 800 / 390 x 844 | Base (the same at both widths) |
|---|---|---|
| Premise and speech premise | passed: one subscriber pair on the tap, `init` received, the first turn reaches the worker as `transcribe`, the answer is spoken through the replacement (`onstart` delivered) | passed |
| Control (a typed message) | passed: one body | passed |
| Second thread, two spoken turns | passed: 2 bodies, both with `thread_id` of the second thread, `attachment_ids: []`; the second body's `history` is the first turn and its answer, each row keyed `text`, none `content`; each turn shown once | **failed:** `thread_id` null in both bodies; the rows are keyed `content` (no `text`); neither turn shown in the open transcript (0 elements each) |
| Draft with a turn unanswered | passed: the input's value is `typed draft`, not disabled, the element at its centre is `profile-chat-composer` (box 176 x 28 at 169,643 / 172 x 28 at 124,774); still `typed draft` after the answer | **failed:** the composer holds `first words` (the transcript overwrote the draft) |
| Held words | passed: 1 body while unanswered; the held line appears 1 ms after the words (box 390 x 38 inside 1280 x 800 / 334 x 51 inside 390 x 844; `scrollWidth` equal to `clientWidth`); the second body goes 3,809 ms / 3,876 ms after the answer's speech ended, and the line goes with it: 2 bodies in all | **failed:** 2 bodies at once (the hold is not wired) and no held line |
| Speaking over the reply (barge-in on) | passed: the detector joins the tap 5 ms / 3 ms after the reply's speech starts (2 -> 3 subscribers); the start of speech alone calls no `cancel` (1 -> 1), the 20 frames do (2) and exactly one further body is posted (1 -> 2); the detector leaves again | **failed:** `onSpeechStart` itself calls `cancel` (1 -> 2), and the frames add none |
| Barge-in off (`conversation_barge_in_enabled` false, snapshot loaded before the arm) | passed: no added tap, no new `cancel`, no new body (bodies 1 -> 1) | **failed:** a new body is posted for the words said over the reply |
| Room open | passed: 1 body to the room (`role: captain`, `attachment_ids: []`), 0 to Ezri's chat | **failed:** 0 to the room, 1 to Ezri's 1:1 chat (the host got the room's words) |
| Refusal (403 `intent_denied`, `rbac`) | passed: the notice `Policy refused this request (rbac). Nothing was sent.` appears after 112 ms / 109 ms, its box (390 x 25 at 101,609 / 334 x 38 at 56,727) is inside the window | **failed:** no notice (dropped) |

**The existing specs on the candidate** (in the slot windows; the lab's `src` equal to the candidate; the bf1029 configs copied from the candidate tree into the lab root; no base run was needed, because the base's `ui/` tree is BF-1133's candidate tree, whose numbers are in the Build notes of `prompts/bf-1133-compact-shows-hearing-and-a-lesson-start-names-its-agent.md`):

| Spec (config) | Candidate | The base's numbers (BF-1133's candidate) |
|---|---|---|
| `bf1029-speech-model-status` (`playwright.bf1029.config.ts`) | 2 passed (18.5 s, peak 2,138 MB) | not recorded there |
| `ad1308s3b-shells` (`playwright.ad1308s3b.config.ts`) | 19 passed, 11 skipped by the spec's own project filters (41.8 s, peak 2,090 MB) | 19 passed, 11 skipped |
| `ad1308s3d-rooms` (`playwright.ad1308s3d.config.ts`) | 24 passed (68 s, peak 2,365 MB) | 24 passed |
| `conversation-viewport` (`playwright.issue1369.config.ts`) | 70 ok and 1 failed (peak 3,132 MB): `baseline: fresh desktop Alpha conversation preserves usable chat and Send` (`conversation-viewport.spec.ts:72`), whose pinned list of denied reads lacks `GET /api/hearing/state` and `GET /api/lessons/status`, the same stale pin that fails on main. My watcher's 9-minute cap ended the run just after its 71st test, so Playwright printed no summary line; the 71 per-test lines are in the log | 70 passed, 1 failed: the same assertion |

**Not shown:** the real microphone, real echo cancellation and real speech recognition (section 12 says a browser cannot measure them), a real vessel's answers, and the Captain's live check.

### Review

The contract reviews and the candidate review each used a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), read-only; delta rounds continued the first reviewer of their stage.

**Contract round 1:** agent `6c2b591c`, 25 minutes: **NOT READY, `Size findings: 0`**, seven P2 and four P3 (11 findings). **Architect revision 1** (17:46 to 17:54Z, exit 4 with one harmless denial): 8 findings adopted and 3 adapted, 70 patches, each applied once.

**Contract round 2** (two reviewers in parallel on revision 1, counted as ONE round). Reviewer A (`6c2b591c`, continued; it fell silent from 18:37 to about 19:20Z and reported after a steering message) found: **R2-1** P3 (the release promise omits the quiet-clock resets and the thread fence's precedence), **R2-2** P3 (the TTS watchdog is not the whole echo gate, and held submissions bypass `canListen`), **R2-3** P3 (browser checks: detector readiness, and the barge-in flag read at arm creation) and **R2-4** P2, injected-only (the thread fence reads `transcriptOwnerRef`, which is written at render, while `sendText` resolves the destination from the store); of round 1's findings 2, 3 and 10 it held not resolved and the other eight resolved. Reviewer B (`537314ff`, fresh, 21 minutes) found one P3 (the mic's shutdown depends on the hand-over, not on 3 minutes, which conflicts with the fence's "the mic stays armed") and held finding 3 of round 1 not resolved and the others resolved. Both re-derived the counts: new test runs 23, retired 24, net -1, M1 failures 42, mutation rows 28, files of Runs A to E 7, 6, 11, 10 and 12. The orchestrator verified R2-1 to R2-4 against the base tree (`conversationController.ts:734` and `796-801`; `ProfileChatTab.tsx:2548`, `1423-1428`, `2502`, `1000` and `2006-2012` of the base file) and applied the reviewers' prescribed text-only repairs to the contract (rule 7, rule 9, a row of section 8, a section 9 bullet, property 7, the browser rows, a code comment of PT-E16, a Limits bullet, DC-E1's bullet, the PR-body bullet and the Captain paragraph; the old clause "With barge-in off ... still dropped" was kept). **R2-4 is recorded, not repaired** (a Limits bullet, a sentence in rule 5 and in property 6, and a section 9 bullet). No third contract round ran, as in BF-1133: the repairs were prescribed text.

**The built candidate's review.** Round 1 (agent `4198fd8c-7583-411b-a56f-114caa7eb2c0`, 23 minutes, done 20:58Z): **NOT READY, `Size findings: 1`**, no code defect (properties 1 to 9 hold by reading). F1 P3, ordinary: CC-E4's comment in `conversationController.ts` says the trust lasts `REPLY_HOLD_MAX_MS` "after the Captain's last utterance" but the code counts from `_replyHoldSince`, the release period's start. F2 P3, injected-only: PT-E23's two comments ("read live" and "held words never go to another thread") omit the accepted last-render limit. F3 P4, size: six unused test-mock lines (the `markAgentReplyComplete` wiring in `bf290`, `bf718` and `audioControl`, two lines each), which the change made unused. **Contract revision 3** (`aa97cf7de`): the two comments, DC-E1's "reads the open thread live" -> "from the tab's last render", and six new test blocks (T290-E3 and E4, T718-E3 and E4, TAC-E7 and E8) that delete the six lines. The repair Builder applied them as file edits. Round 2 (a delta review by the same agent, done 21:20Z): **READY, `Size findings: 0`**: F1, F2 and F3 resolved; the delta is exactly nine hunks in five files (7 insertions, 11 deletions) and the contract's blocks match the staged lines.

**`Size findings`:** the contract rounds 0 and 0; the candidate 1 (the six unused test-mock lines, found in round 1, deleted in the repair and confirmed by the delta review).

**The commits.** The twelve candidate paths are committed together as `13f3b008723904f48224b80f55f131d49f1615f5` (the tree `1cc60fd8e10b495b7effb08ce9de8248ee08b80d`: the staged tree that the whole-suite run, the campaign and the browser runs above ran on; its `ui/` tree is `bf2a71885e3f3b8eb24e3e74c4988c357c162334`; the commit's message was amended once, before anything was pushed, to put the findings F282 and F270 against the right symptoms, so its hash is not the `ff204f5f4` that earlier notes of this lane name). Main then moved (`391cbf9bc`, the merge of pull request #2273: 20 paths, 15 of them under `src/` and `tests/`, none under `ui/`), and the merge of `origin/main` into this branch is `831350a80a175a7d46c02e587fe3dba24e28073f`; it leaves the `ui/` tree as it was, so the measurements above are of the tree that the pull request carries. The contract's revision 4 (a header change only: the status and a `Revised by` line), these Build notes, the PROGRESS entry, DECISIONS.md's entry DC-E1 and the regenerated ledger pair are the documents commit, which a fresh `Diff Reviewer` audits before it is made.

### Departures

None from the contract's blocks: the Builders took none, the changed files equal the Architect's emitted files and no finding blocked. The slips of this batch, all corrected or recorded here:

- The first commit of the contract failed on an untracked path again (stage by path first).
- The first M1 Builder used about 100 tool calls against a budget of 90: its checks of the 42 failures took the rest. Its result was verified before its report was read.
- The contract's by-reading expectation that no other file would print more `not wrapped in act` lines than on the base was wrong for `bf292` (59 against 55); measured and stated above, nothing silenced.

### Findings recorded

To be filed on #2034 after the merge, numbers assigned then (the orchestrator files them there, after it checks #2034 for duplicates; no new issue). Line anchors in this section are those of the committed head `831350a80`; the contract's section 9 gives the Architect's by-reading anchors, which differ by a few lines. The duplicate check of 2026-12-25 (22:22Z, a dump of the issue's body and 130 comments, with a positive and a negative control) found no row for the thread fence, the held-words drop or the two-transcripts case; it found F251 (repaired by BF-1091) beside the watchdog item and F281 and F343 beside the failed-send item, none of them a duplicate (below).

- **R2-4** (P2, injected-only, by reading; found by contract review round 2): the thread fence compares `transcriptOwnerRef.current.threadId` (`ProfileChatTab.tsx:2548`, `:2561`), which the tab writes while it renders (`:997-998`), while `sendText` resolves its destination from the store when it runs (`resolveProfileThreadId` over `useStore.getState()`, `:1984-1987`). Between a store change of the open thread and the render after it, held words said in the old thread pass the fence and post to the new one. Repair with the next change to the fence: compare against the same resolution `sendText` uses, and add a case whose handoff falls before the render.
- **The controller's own post is unused** (P3, size): the one production caller of `armConversationMode` (`ProfileChatTab.tsx:2582`) always supplies `submitTranscript`, so the built-in post (its own `jsonPost`, `onAgentReply`, `onRefused`, `markAgentReplyComplete`, the `agent_speaking` state with its detector branch and `_onVadSpeechStart`'s barge-in) has no production caller. The arm supplies neither `historyProvider` nor `onTranscript`, which are checked before the submit branch (`conversationController.ts:648-658`), and it always supplies `replyActive`, so the plain release timer (`:776-782`) is unused in production too. Its removal is the next slice; it rewrites about 25 cases of `conversationController.test.ts`.
- **Held words are dropped without a sign** when he selects another crew member or the arm ends (P3, ordinary reach).
- **Two transcripts delivered before one render can both be posted** (P3, rare).
- **A send whose request fails shows no error in a chat that has a thread** (P3, typed and spoken alike, by reading): the catch writes `(communication error)` to the per-agent buffer (`ProfileChatTab.tsx:2280`, `:2462`), and such a chat shows its thread's rows. Related and not a duplicate: F281 (the same buffer-only mechanism for the vessel's own failed `/personality` reply) and F343 (what a throw after the reply was read leaves settled).
- **The TTS watchdogs can clear the tab's own-speech gate before a reply finishes** (P3): 45 s without an expected length (every browser-spoken chunk; `PTT_TTS_WATCHDOG_MS`, `ProfileChatTab.tsx:374`), at most 5 min for a server chunk (`PTT_TTS_WATCHDOG_MAX_MS`, `:384`), or a 5 s sentence gap (`PTT_SENTENCE_GAP_MS`, `:396`). The mic can then accept transcripts only if the meeting-wide speaker gate is also open, and audio still playing can be transcribed as his words. This is unchanged in calls; the chat now shares it. Related and not a duplicate: F251 (repaired by BF-1091), which raised the server chunk's ceiling and left a start without an expected length at 45 s on purpose.
- **F342 and F350** stay as filed.
- **Marked repaired by BF-1135:** F286, F269, F282, F283, F270 and F285. Under F286 add that his own spoken turns were also missing from the history, the transcript overwrote the composer, and case H2 had not asserted the text key; under F269 that speech in a group room without a call went to the host's 1:1 chat; and one new row, repaired here: in calls, words held past the 180 s bound vanished when the answer was still pending.
