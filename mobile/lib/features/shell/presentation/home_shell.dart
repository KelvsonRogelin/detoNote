import 'package:flutter/material.dart';

import '../../../core/network/api_scope.dart';
import '../../../core/navigation/app_navigation.dart';
import '../../challenge/data/challenge_repository.dart';
import '../../challenge/presentation/challenge_screen.dart';
import '../../challenge/state/challenge_controller.dart';
import '../../donation/presentation/donation_screen.dart';
import '../../explore/presentation/explore_screen.dart';
import '../../friends/data/friends_repository.dart';
import '../../friends/presentation/friends_screen.dart';
import '../../friends/state/friends_controller.dart';
import '../../friends/state/friends_scope.dart';
import '../../guides/presentation/guides_screen.dart';
import '../../home/presentation/home_screen.dart';
import '../../library/data/library_repository.dart';
import '../../library/presentation/library_screen.dart';
import '../../library/state/library_controller.dart';
import '../../library/state/library_scope.dart';
import '../../notifications/data/notifications_repository.dart';
import '../../notifications/state/notifications_controller.dart';
import '../../notifications/state/notifications_scope.dart';
import '../../profile/presentation/profile_screen.dart';
import '../../support/presentation/support_screen.dart';

const List<_ShellDestination> _destinations = <_ShellDestination>[
  _ShellDestination(Icons.home_outlined, Icons.home, 'Início'),
  _ShellDestination(Icons.explore_outlined, Icons.explore, 'Catálogo'),
  _ShellDestination(
    Icons.videogame_asset_outlined,
    Icons.videogame_asset,
    'Biblioteca',
  ),
  _ShellDestination(Icons.group_outlined, Icons.group, 'Amigos'),
  _ShellDestination(Icons.menu_book_outlined, Icons.menu_book, 'Guias'),
  _ShellDestination(
    Icons.emoji_events_outlined,
    Icons.emoji_events,
    'Desafios',
  ),
  _ShellDestination(Icons.favorite_border, Icons.favorite, 'Doações'),
  _ShellDestination(Icons.person_outline, Icons.person, 'Perfil'),
];

/// Estrutura principal do app autenticado: um menu compacto na barra inferior.
///
/// As telas sao mantidas vivas via [IndexedStack] para preservar o estado
/// (rolagem, filtros) ao alternar entre abas.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  /// Destinos que sao abas do menu: caminho interno -> indice da aba.
  static const Map<String, int> _tabRoutes = <String, int>{
    '/catalogo': 1,
    '/minha-biblioteca': 2,
    '/amigos': 3,
    '/desafios': 5,
  };

  int _index = 0;
  LibraryController? _library;
  ChallengeController? _challenges;
  FriendsController? _friends;
  NotificationsController? _notifications;

  @override
  void initState() {
    super.initState();
    // Avisos (sino do app e notificacao do sistema) pedem navegacao por aqui.
    AppNavigation.target.addListener(_onNavigationTarget);
    WidgetsBinding.instance.addPostFrameCallback((_) => _onNavigationTarget());
  }

  /// Consome o destino pedido e leva o jogador a tela correspondente.
  void _onNavigationTarget() {
    final String? path = AppNavigation.target.value;
    if (path == null) return;
    AppNavigation.target.value = null;
    if (!mounted) return;

    final int? index = _tabRoutes[path];
    if (index != null) {
      _selectTab(index);
      return;
    }
    // Suporte nao e uma aba: abre como tela empilhada sobre o shell.
    if (path == '/suporte') {
      Navigator.of(context).push(
        MaterialPageRoute<void>(builder: (_) => const SupportScreen()),
      );
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Cria os controllers uma vez, com o ApiClient compartilhado. A biblioteca
    // alimenta o "Catálogo" e a Home; os desafios aparecem na Home e na aba.
    final api = ApiScope.of(context);
    _library ??= LibraryController(LibraryRepository(api))..load();
    _challenges ??= ChallengeController(ChallengeRepository(api))..load();
    _friends ??= FriendsController(FriendsRepository(api))..load();
    _notifications ??= NotificationsController(NotificationsRepository(api))..load();
  }

  @override
  void dispose() {
    AppNavigation.target.removeListener(_onNavigationTarget);
    _library?.dispose();
    _challenges?.dispose();
    _friends?.dispose();
    _notifications?.dispose();
    super.dispose();
  }

  List<Widget> get _screens => <Widget>[
        HomeScreen(
          onOpenCatalog: () => _selectTab(1),
          onOpenLibrary: () => _selectTab(2),
          challenge: _challenges!,
          onOpenChallenges: () => _selectTab(5),
        ),
        ExploreScreen(onBack: _backToHome),
        LibraryScreen(onBack: _backToHome),
        FriendsScreen(onBack: _backToHome),
        GuidesScreen(onBack: _backToHome),
        ChallengeScreen(controller: _challenges!, onBack: _backToHome),
        DonationScreen(onBack: _backToHome),
        ProfileScreen(onBack: _backToHome),
      ];

  void _selectTab(int index) => setState(() => _index = index);

  /// Seta de voltar das abas: devolve o jogador para a Home (Inicio).
  void _backToHome() => _selectTab(0);

  Future<void> _openNavigationMenu() {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (BuildContext sheetContext) {
        return SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                child: Text(
                  'Navegar para',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              for (int i = 0; i < _destinations.length; i++)
                ListTile(
                  leading: Icon(
                    _index == i
                        ? _destinations[i].selectedIcon
                        : _destinations[i].icon,
                  ),
                  title: Text(_destinations[i].label),
                  selected: _index == i,
                  onTap: () {
                    Navigator.of(sheetContext).pop();
                    _selectTab(i);
                  },
                ),
            ],
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return LibraryScope(
      controller: _library!,
      child: FriendsScope(
        controller: _friends!,
        child: NotificationsScope(
          controller: _notifications!,
          // O gesto/botao de voltar do Android nao deve fechar o app quando o
          // jogador esta em outra aba: volta para a Home (Inicio). Na propria
          // Home o `canPop` fica `true` e o voltar segue o padrao (sair).
          child: PopScope(
            canPop: _index == 0,
            onPopInvokedWithResult: (bool didPop, Object? result) {
              if (didPop) return;
              setState(() => _index = 0);
            },
            child: Scaffold(
              body: IndexedStack(index: _index, children: _screens),
              bottomNavigationBar: BottomAppBar(
                height: 64,
                padding: EdgeInsets.zero,
                child: Center(
                  child: IconButton(
                    tooltip: 'Abrir menu de navegação',
                    onPressed: _openNavigationMenu,
                    icon: const Icon(Icons.menu_rounded),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _ShellDestination {
  const _ShellDestination(this.icon, this.selectedIcon, this.label);

  final IconData icon;
  final IconData selectedIcon;
  final String label;
}
