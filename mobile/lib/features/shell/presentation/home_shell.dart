import 'package:flutter/material.dart';

import '../../../core/network/api_scope.dart';
import '../../challenge/data/challenge_repository.dart';
import '../../challenge/presentation/challenge_screen.dart';
import '../../challenge/state/challenge_controller.dart';
import '../../donation/presentation/donation_screen.dart';
import '../../explore/presentation/explore_screen.dart';
import '../../guides/presentation/guides_screen.dart';
import '../../home/presentation/home_screen.dart';
import '../../library/data/library_repository.dart';
import '../../library/presentation/library_screen.dart';
import '../../library/state/library_controller.dart';
import '../../library/state/library_scope.dart';
import '../../profile/presentation/profile_screen.dart';

/// Estrutura principal do app autenticado: barra inferior com 7 abas.
///
/// As telas sao mantidas vivas via [IndexedStack] para preservar o estado
/// (rolagem, filtros) ao alternar entre abas.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;
  LibraryController? _library;
  ChallengeController? _challenges;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Cria os controllers uma vez, com o ApiClient compartilhado. A biblioteca
    // alimenta o "Catálogo" e a Home; os desafios aparecem na Home e na aba.
    final api = ApiScope.of(context);
    _library ??= LibraryController(LibraryRepository(api))..load();
    _challenges ??= ChallengeController(ChallengeRepository(api))..load();
  }

  @override
  void dispose() {
    _library?.dispose();
    _challenges?.dispose();
    super.dispose();
  }

  List<Widget> get _screens => <Widget>[
        HomeScreen(
          onOpenCatalog: () => _selectTab(1),
          onOpenLibrary: () => _selectTab(2),
          challenge: _challenges!,
          onOpenChallenges: () => _selectTab(4),
        ),
        const ExploreScreen(),
        const LibraryScreen(),
        const GuidesScreen(),
        ChallengeScreen(controller: _challenges!),
        const DonationScreen(),
        const ProfileScreen(),
      ];

  void _selectTab(int index) => setState(() => _index = index);

  @override
  Widget build(BuildContext context) {
    return LibraryScope(
      controller: _library!,
      child: Scaffold(
        body: IndexedStack(index: _index, children: _screens),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _index,
          onDestinationSelected: _selectTab,
          destinations: const <NavigationDestination>[
            NavigationDestination(
              icon: Icon(Icons.home_outlined),
              selectedIcon: Icon(Icons.home),
              label: 'Início',
            ),
            NavigationDestination(
              icon: Icon(Icons.explore_outlined),
              selectedIcon: Icon(Icons.explore),
              label: 'Catálogo',
            ),
            NavigationDestination(
              icon: Icon(Icons.videogame_asset_outlined),
              selectedIcon: Icon(Icons.videogame_asset),
              label: 'Biblioteca',
            ),
            NavigationDestination(
              icon: Icon(Icons.menu_book_outlined),
              selectedIcon: Icon(Icons.menu_book),
              label: 'Guias',
            ),
            NavigationDestination(
              icon: Icon(Icons.emoji_events_outlined),
              selectedIcon: Icon(Icons.emoji_events),
              label: 'Desafios',
            ),
            NavigationDestination(
              icon: Icon(Icons.favorite_border),
              selectedIcon: Icon(Icons.favorite),
              label: 'Doações',
            ),
            NavigationDestination(
              icon: Icon(Icons.person_outline),
              selectedIcon: Icon(Icons.person),
              label: 'Perfil',
            ),
          ],
        ),
      ),
    );
  }
}
