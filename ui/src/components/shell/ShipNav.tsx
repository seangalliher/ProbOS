/* AD-1308 S2b: the navigation band. Crew, Conversations, Work, Knowledge and Settings at the top left, with the stage tabs
 * (off the canvas) and the badge slot after them; below SHIP_NAV_WIDE_MIN it keeps Conversations and folds the rest into a
 * Navigate disclosure (S2b-D2). Each item runs one existing initializer: 2a's host keeps the surfaces one at a time. */

import { memo, useEffect, useId, useRef, useState } from 'react';
import { SHIP_DESTINATIONS, type ShipDestination } from '../../navigation/shipDestinations';
import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import CommercialOverlayBadge from '../CommercialOverlayBadge';
import { ChevronDown } from '../icons/Glyphs';
import { Button } from '../ui/Button';
import { Disclosure } from '../ui/Disclosure';
import { useInsetProducer } from '../ui/indicatorInset';
import { color, font, z } from '../ui/tokens';
import { ViewSwitcher, useStageFallback } from '../ViewSwitcher';
import { NAV_MORE_ID, navItemId } from './navAnchors';

export const SHIP_NAV_WIDE_MIN = 900;

const ITEM_STYLE: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'center', gap: 6,
  padding: '4px 10px', borderRadius: 12,
  border: '1px solid rgba(240,176,96,0.35)', background: 'rgba(20,22,30,0.85)',
  fontFamily: font.mono, fontSize: 11, fontWeight: 600, letterSpacing: 0.5,
  cursor: 'pointer', whiteSpace: 'nowrap',
};

const LIST_ITEM_STYLE: React.CSSProperties = { ...ITEM_STYLE, width: '100%', justifyContent: 'flex-start' };

const readWidth = (): number => (Number.isFinite(window.innerWidth) ? Math.max(0, window.innerWidth) : 0);

export const ShipNav = memo(function ShipNav(): React.JSX.Element {
  const settingsOpen = useSettingsStore((s) => s.open);
  const current = useStore((s) => SHIP_DESTINATIONS.filter((d) => d.isCurrent(s, { open: settingsOpen })).map((d) => d.id).join(' ')).split(' ');
  // The stage fallback must run whether or not the tabs are rendered (they are folded into the list below SHIP_NAV_WIDE_MIN).
  useStageFallback();
  const offCanvas = useStore((s) => s.mainViewer !== 'canvas');
  const [width, setWidth] = useState(readWidth);
  const [listOpen, setListOpen] = useState(false);
  const rootRef = useRef<HTMLElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const listId = useId();
  const wide = width >= SHIP_NAV_WIDE_MIN;
  const listShown = !wide && listOpen;
  // The band's rect, for the quarters to start below it (AD-1308 S3c-D4, S3c-D5).
  useInsetProducer('band', 'top', () => [rootRef.current]);

  useEffect(() => {
    const onResize = (): void => {
      const next = readWidth();
      setWidth(next);
      if (next >= SHIP_NAV_WIDE_MIN) setListOpen(false);
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  useEffect(() => {
    if (!listShown) return;
    const onPointerDown = (event: PointerEvent): void => {
      if (!rootRef.current?.contains(event.target as Node)) setListOpen(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    return () => document.removeEventListener('pointerdown', onPointerDown);
  }, [listShown]);

  const choose = (destination: ShipDestination): void => {
    destination.open({ store: useStore, settings: useSettingsStore });
    setListOpen(false);
  };

  const onKeyDown = (event: React.KeyboardEvent): void => {
    if (event.key !== 'Escape' || !listShown) return;
    event.preventDefault();
    setListOpen(false);
    toggleRef.current?.focus();
  };

  const itemColor = (destination: ShipDestination): string => (current.includes(destination.id) ? color.amber : color.text);
  const ariaCurrent = (destination: ShipDestination): 'page' | undefined => (current.includes(destination.id) ? 'page' : undefined);

  const destinationItem = (destination: ShipDestination, style: React.CSSProperties): React.JSX.Element => {
    const isConversations = destination.id === 'conversations';
    return (
      <Button
        key={destination.id}
        id={navItemId(destination.id)}
        {...(isConversations ? {
          'data-testid': 'crew-collab-pill',
          title: 'Conversations: 1:1 and group conversations with the crew',
        } : undefined)}
        aria-current={ariaCurrent(destination)}
        onClick={() => choose(destination)}
        style={{ ...style, color: itemColor(destination) }}
      >
        {isConversations && (
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor"
            strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="6" cy="6" r="2.2" /><path d="M2 13c0-2.2 1.8-3.8 4-3.8s4 1.6 4 3.8" />
            <path d="M11 5.2a2 2 0 0 1 0 3.6" /><path d="M11.5 9.4c1.8 0 3 1.4 3 3.2" />
          </svg>
        )}
        {destination.label}
      </Button>
    );
  };

  const conversations = SHIP_DESTINATIONS.find((d) => d.id === 'conversations');
  const others = SHIP_DESTINATIONS.filter((d) => d.id !== 'conversations');

  return (
    <nav
      ref={rootRef}
      aria-label="Ship navigation"
      data-testid="ship-nav"
      onKeyDown={onKeyDown}
      style={{
        position: 'fixed', top: 12, left: 12,
        // While the Navigate list is shown the nav paints above the room and Records (AD-1308 S3c-D7).
        zIndex: listShown ? z.menu : z.launcher,
        display: 'flex', alignItems: 'center', gap: 4, flexWrap: 'nowrap',
        maxWidth: 'calc(100vw - 120px)',
      }}
    >
      {wide ? (
        <>
          {SHIP_DESTINATIONS.map((d) => destinationItem(d, ITEM_STYLE))}
          <ViewSwitcher placement="inline" />
        </>
      ) : (
        <>
          {conversations && destinationItem(conversations, ITEM_STYLE)}
          <Disclosure
            ref={toggleRef}
            id={NAV_MORE_ID}
            expanded={listShown}
            onToggle={() => setListOpen((open) => !open)}
            controls={listId}
            style={{ ...ITEM_STYLE, color: color.text }}
          >
            Navigate
            <ChevronDown size={10} />
          </Disclosure>
          {listShown && (
            <ul
              id={listId}
              style={{
                position: 'absolute', top: 'calc(100% + 4px)', left: 0, margin: 0, padding: 4, listStyle: 'none',
                minWidth: 180, display: 'flex', flexDirection: 'column', gap: 4,
                background: color.panel, border: `1px solid ${color.panelEdge}`, borderRadius: 8,
              }}
            >
              {others.map((d) => <li key={d.id}>{destinationItem(d, LIST_ITEM_STYLE)}</li>)}
              {offCanvas && (
                <li>
                  <div style={{ color: color.label, fontFamily: font.mono, fontSize: 10, letterSpacing: 1, padding: '4px 2px' }}>View</div>
                  <ViewSwitcher placement="list" onSelect={() => setListOpen(false)} />
                </li>
              )}
            </ul>
          )}
        </>
      )}
      {/* AD-944: the commercial-overlay status badge outlived the retired toolbar.
          It is invisible in the default OSS build (renders null when no overlay is
          loaded) but must stay mounted. Re-homed to the end of the top-left band. */}
      <CommercialOverlayBadge />
    </nav>
  );
});
