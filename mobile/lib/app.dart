import 'package:flutter/material.dart';

import 'core/config/app_config.dart';
import 'core/network/api_client.dart';
import 'core/network/api_scope.dart';
import 'core/storage/token_storage.dart';
import 'core/theme/app_theme.dart';
import 'core/theme/theme_controller.dart';
import 'features/auth/data/auth_repository.dart';
import 'features/auth/presentation/choose_username_screen.dart';
import 'features/auth/presentation/login_screen.dart';
import 'features/auth/state/auth_controller.dart';
import 'features/auth/state/auth_scope.dart';
import 'features/onboarding/presentation/onboarding_screen.dart';
import 'features/shell/presentation/home_shell.dart';
import 'shared/widgets/detonote_mark.dart';

/// Raiz do app: monta as dependencias (API, armazenamento e autenticacao)
/// e decide qual fluxo exibir conforme o estado de sessao.
class GameHubApp extends StatefulWidget {
  const GameHubApp({super.key});

  @override
  State<GameHubApp> createState() => _GameHubAppState();
}

class _GameHubAppState extends State<GameHubApp> with WidgetsBindingObserver {
  late final ApiClient _api = ApiClient();
  late final ThemeController _theme = ThemeController();
  late final AuthController _auth = AuthController(
    repository: AuthRepository(_api),
    storage: TokenStorage(),
  );

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    // Valida o token salvo (se existir) antes de mostrar qualquer tela.
    _auth.bootstrap();
    // Restaura a preferencia de tema salva pelo jogador.
    _theme.bootstrap();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _theme.dispose();
    _auth.dispose();
    _api.dispose();
    super.dispose();
  }

  @override
  void didChangePlatformBrightness() {
    // Em "Sistema", reaplica a paleta quando o tema do aparelho muda.
    if (_theme.mode == ThemeMode.system) setState(() {});
  }

  Brightness get _resolvedBrightness {
    switch (_theme.mode) {
      case ThemeMode.light:
        return Brightness.light;
      case ThemeMode.dark:
        return Brightness.dark;
      case ThemeMode.system:
        return WidgetsBinding.instance.platformDispatcher.platformBrightness;
    }
  }

  @override
  Widget build(BuildContext context) {
    return ApiScope(
      client: _api,
      child: AuthScope(
        controller: _auth,
        child: ThemeScope(
          controller: _theme,
          child: ListenableBuilder(
            listenable: _theme,
            builder: (BuildContext context, _) {
              final Brightness brightness = _resolvedBrightness;
              // A paleta global DEVE ser reaplicada aqui dentro: e este builder
              // que reage a troca de tema. Aplicada fora dele, o MaterialApp
              // mudava para o tema claro enquanto os widgets continuavam lendo
              // as cores do tema antigo (texto claro sobre fundo claro).
              AppColors.apply(
                brightness == Brightness.dark ? GhPalette.dark : GhPalette.light,
              );
              return MaterialApp(
                title: AppConfig.appName,
                debugShowCheckedModeBanner: false,
                theme: AppTheme.light(),
                darkTheme: AppTheme.dark(),
                themeMode: _theme.mode,
                // Os widgets leem AppColors direto (estatico), entao precisam
                // ser reconstruidos para reler a paleta nova. Fazemos isso
                // reconstruindo a arvore (sem KeyedSubtree por brilho): uma key
                // por brilho reCRIAVA a subarvore e zerava o estado do HomeShell,
                // jogando o jogador de volta para a Home ao trocar o tema.
                // Toda a cadeia abaixo e' nao-const para o rebuild alcancar as
                // telas, preservando os States (aba atual, rolagem, filtros).
                home: _AuthGate(),
              );
            },
          ),
        ),
      ),
    );
  }
}

/// Alterna entre splash, login e o shell principal de acordo com a sessao.
class _AuthGate extends StatelessWidget {
  const _AuthGate();

  @override
  Widget build(BuildContext context) {
    final AuthController auth = AuthScope.of(context);

    switch (auth.status) {
      case AuthStatus.checking:
        return _SplashScreen();
      case AuthStatus.authenticated:
        // Usuario novo (tutorial ainda nao visto) cai no onboarding antes do
        // shell; quem ja concluiu (web ou app) vai direto para o app.
        if (auth.needsOnboarding) return OnboardingScreen();
        // Contas antigas (sem username) escolhem o identificador publico antes
        // de usar o app — mesma regra aplicada no portal web.
        if (auth.needsUsername) return ChooseUsernameScreen();
        return HomeShell();
      case AuthStatus.unauthenticated:
        return LoginScreen();
    }
  }
}

/// Tela de carregamento enquanto o token salvo e validado.
class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            DetoNoteMark(width: 140),
            SizedBox(height: 24),
            SizedBox(
              width: 22,
              height: 22,
              child: CircularProgressIndicator(strokeWidth: 2.4),
            ),
          ],
        ),
      ),
    );
  }
}
