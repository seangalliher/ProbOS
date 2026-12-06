import { createContext, useContext } from 'react';
import type { DestinationPresenter } from './destinations';
import { navigate } from './navigate';

/** AD-1308 S3b (S3b-D5): the presenter of the shell this subtree is mounted in. The full App provides none (navigate). */
export const DestinationPresenterContext = createContext<DestinationPresenter>(navigate);

export function useDestinationPresenter(): DestinationPresenter {
  return useContext(DestinationPresenterContext);
}
