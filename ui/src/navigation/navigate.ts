import { useStore } from '../store/useStore';
import { openDestination, type DestinationOutcome, type DestinationRef } from './destinations';

/** The production binding of openDestination (AD-1308 S1). Call sites use this; tests may use openDestination with fakes. */
export function navigate(ref: DestinationRef): DestinationOutcome {
  return openDestination(ref, { store: useStore });
}
