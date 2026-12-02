/// Écran 2 de la connexion : saisir le code reçu par email.
///
/// Dès que 6 chiffres sont saisis, le code est envoyé automatiquement : un
/// tap de moins. Si la connexion réussit, on ne navigue pas nous-mêmes :
/// l'état de connexion change et le routeur affiche l'accueil (voir router.dart).
library;

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/auth/auth_controller.dart';
import '../../l10n/generated/app_localizations.dart';
import 'error_messages.dart';

class CodeScreen extends ConsumerStatefulWidget {
  const CodeScreen({required this.email, super.key});

  final String email;

  @override
  ConsumerState<CodeScreen> createState() => _CodeScreenState();
}

class _CodeScreenState extends ConsumerState<CodeScreen> {
  final _code = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _verify() async {
    if (_code.text.length != 6 || _busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(authControllerProvider.notifier).verifyCode(widget.email, _code.text);
    } catch (error) {
      if (mounted) {
        setState(() => _error = apiErrorMessage(AppLocalizations.of(context), error));
        _code.clear();
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _resend() async {
    setState(() => _error = null);
    try {
      await ref.read(authControllerProvider.notifier).requestCode(widget.email);
    } catch (error) {
      if (mounted) setState(() => _error = apiErrorMessage(AppLocalizations.of(context), error));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.codeTitle)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(l10n.codeIntro(widget.email), style: theme.textTheme.bodyLarge),
              const SizedBox(height: 24),
              TextField(
                key: const Key('code-field'),
                controller: _code,
                autofocus: true,
                keyboardType: TextInputType.number,
                // Sur iPhone, propose le code reçu par email au-dessus du clavier.
                autofillHints: const [AutofillHints.oneTimeCode],
                inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(6)],
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineMedium?.copyWith(letterSpacing: 12),
                decoration: InputDecoration(labelText: l10n.codeLabel),
                onChanged: (value) {
                  if (value.length == 6) _verify();
                },
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
              ],
              const SizedBox(height: 24),
              FilledButton(
                key: const Key('verify-button'),
                onPressed: _busy ? null : _verify,
                child: _busy
                    ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                    : Text(l10n.verify),
              ),
              TextButton(onPressed: _busy ? null : _resend, child: Text(l10n.resendCode)),
            ],
          ),
        ),
      ),
    );
  }
}
