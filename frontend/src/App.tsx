import { Provider } from 'react-redux';
import { store } from './store/store';
import { LogInteractionScreen } from './components/LogInteraction/LogInteractionScreen';

function App() {
  return (
    <Provider store={store}>
      <LogInteractionScreen />
    </Provider>
  );
}

export default App;
