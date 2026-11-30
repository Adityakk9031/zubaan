import { View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ClerkSignIn } from '../components/ClerkSignIn';
import { C, Card, Hero, IconTile, s, Screen, T } from '../components/ui';

/** Login with Clerk: phone + code, email + code or Google — whatever is switched on in the Clerk dashboard. */
export default function Login() {
  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <Screen>
        <Hero>
          <T kind="h1" style={{ color: '#fff' }}>ज़ुबान</T>
          <T kind="label" style={{ color: '#FFE8D6' }}>बोला हुआ सौदा, पक्का हिसाब · Spoken deal, sealed hisab</T>
        </Hero>

        <View style={[s.row, { justifyContent: 'center', gap: 18 }]}>
          <IconTile icon="call" color={C.worker} size={52} />
          <IconTile icon="mail" color={C.boss} size={52} />
          <IconTile icon="logo-google" color={C.brand} size={52} />
        </View>
        <T kind="label" style={{ textAlign: 'center' }}>
          फ़ोन नंबर, ईमेल या Google से लॉगिन करें · Log in with phone, email or Google
        </T>

        <Card style={{ alignItems: 'center', paddingHorizontal: 4 }}>
          <ClerkSignIn />
        </Card>

        <T kind="small" style={{ textAlign: 'center' }}>
          ठेकेदार और मज़दूर दोनों अपने-अपने फ़ोन से लॉगिन करें · Thekedar and mazdoor each log in on their own phone
        </T>
      </Screen>
    </SafeAreaView>
  );
}
