import {
  Baloo2_500Medium, Baloo2_600SemiBold, Baloo2_700Bold, Baloo2_800ExtraBold, useFonts,
} from '@expo-google-fonts/baloo-2';
import { SplashScreen, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { C, F } from '../components/ui';
import { AuthProvider, useAuth } from '../lib/auth';
import { ModeProvider } from '../lib/mode';

void SplashScreen.preventAutoHideAsync().catch(() => {});

export default function RootLayout() {
  const [loaded, error] = useFonts({ Baloo2_500Medium, Baloo2_600SemiBold, Baloo2_700Bold, Baloo2_800ExtraBold });
  if (!loaded && !error) return null; // keep the splash until fonts are ready (system font if they fail)
  return (
    <AuthProvider>
      <ModeProvider>
        <StatusBar style="dark" />
        <Routes />
      </ModeProvider>
    </AuthProvider>
  );
}

/**
 * Login off (no EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY): every screen is open.
 * Login on (Clerk): signed out -> /login; signed in but not registered -> /register; otherwise the app.
 */
function Routes() {
  const { enabled, ready, signedIn, party } = useAuth();

  useEffect(() => {
    if (ready) void SplashScreen.hideAsync().catch(() => {});
  }, [ready]);
  if (!ready) return null;

  const inApp = !enabled || (signedIn && !!party);
  const needsLogin = enabled && !signedIn;
  const needsRegister = enabled && signedIn && !party;

  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: C.bg },
        headerShadowVisible: false,
        headerTitleStyle: { fontFamily: F.bold, fontSize: 20, color: C.ink },
        headerTintColor: C.brand,
        contentStyle: { backgroundColor: C.bg },
      }}
    >
      <Stack.Protected guard={inApp} redirectTo={needsLogin ? '/login' : '/register'}>
        <Stack.Screen name="index" options={{ headerShown: false }} />
        <Stack.Screen name="new" options={{ title: 'नया सौदा · New deal' }} />
        <Stack.Screen name="deal/[id]/index" options={{ title: 'सौदा · Deal' }} />
        <Stack.Screen name="deal/[id]/hisab" options={{ title: 'हिसाब · Hisab' }} />
        <Stack.Screen name="deal/[id]/proof" options={{ title: 'सबूत · Proof' }} />
        <Stack.Screen name="bocw/[id]" options={{ title: 'लेबर कार्ड · BOCW' }} />
      </Stack.Protected>
      <Stack.Protected guard={needsLogin} redirectTo="/">
        <Stack.Screen name="login" options={{ headerShown: false }} />
      </Stack.Protected>
      <Stack.Protected guard={needsRegister} redirectTo="/">
        <Stack.Screen name="register" options={{ headerShown: false }} />
      </Stack.Protected>
      {/* always reachable, even logged out: the setup check */}
      <Stack.Screen name="check" options={{ title: 'सिस्टम जाँच · System check' }} />
    </Stack>
  );
}
