"""POLIA workspace: display-only controller, no runtime or project mutations."""
from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QSplitter, QToolBar


class WorkspaceLayout(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.root = window.centralWidget()
        if not isinstance(self.root, QSplitter) or self.root.count() != 2:
            raise RuntimeError('POLIA: layout vertical incompatível')
        self.middle, self.console = self.root.widget(0), self.root.widget(1)
        if (not isinstance(self.middle, QSplitter) or self.middle.count() != 2
                or self.middle.widget(0) is not window.tree
                or self.middle.widget(1) is not window.workspace
                or not self.console.isAncestorOf(window.console)):
            raise RuntimeError('POLIA: painéis incompatíveis')
        self.tree = window.tree
        self.root.setCollapsible(0, False)
        self.root.setCollapsible(1, False)
        self.middle.setCollapsible(0, False)
        self.middle.setCollapsible(1, False)
        self.root.setStretchFactor(0, 1)
        self.root.setStretchFactor(1, 0)
        self.middle.setStretchFactor(0, 0)
        self.middle.setStretchFactor(1, 1)
        self.tree_width, self.console_height = 220, 180
        self.saved = None
        menu = window.menuBar().addMenu('Exibir')
        self.screen_action = self.action(menu, 'Tela cheia', 'F11', self.screen, True)
        self.tree_action = self.action(menu, 'Árvore do projeto', 'Ctrl+Shift+E', self.show_tree, True)
        self.console_action = self.action(menu, 'Console', 'Ctrl+Shift+J', self.show_console, True)
        self.focus_action = self.action(menu, 'Modo foco', 'Ctrl+Shift+F', self.focus, True)

        self.action(menu, 'Minimizar janela', 'Ctrl+M',
                    lambda *_: window.showMinimized())
        self.action(menu, 'Restaurar janela', 'Ctrl+Shift+M',
                    lambda *_: window.showNormal())
        self.action(menu, 'Maximizar janela', 'Ctrl+Alt+M',
                    lambda *_: window.showMaximized())
        menu.addSeparator()
        self.action(menu, 'Restaurar workspace', 'Ctrl+Shift+R', self.reset)
        toolbar = next(iter(window.findChildren(QToolBar)), None)
        if toolbar is not None:
            toolbar.addSeparator()
            toolbar.addAction(self.focus_action)
            toolbar.addAction(self.console_action)
        self.console.hide()
        self.sync()
        # Set state before studio.py / BootCurtain shows the main window.
        window.setWindowState(Qt.WindowState.WindowMaximized)
        self.sync()
        QTimer.singleShot(0, self.size_panels)

    def action(self, menu, text, shortcut, fn, checkable=False):
        a = QAction(text, self.window)
        a.setCheckable(checkable)
        a.setShortcut(QKeySequence(shortcut))
        a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        a.triggered.connect(fn)
        menu.addAction(a)
        return a

    def sync(self):
        self.tree_action.setChecked(not self.tree.isHidden())
        self.console_action.setChecked(not self.console.isHidden())
        self.focus_action.setChecked(self.saved is not None)
        self.screen_action.setChecked(self.window.isFullScreen())

    def remember_sizes(self):
        if not self.tree.isHidden() and self.tree.width() > 0:
            self.tree_width = self.tree.width()
        if not self.console.isHidden() and self.console.height() > 0:
            self.console_height = self.console.height()

    def size_panels(self):
        if not self.tree.isHidden():
            total = max(self.middle.width() - self.middle.handleWidth(), 2)
            width = min(max(180, self.tree_width), max(1, total // 3))
            self.middle.setSizes([width, total - width])
        if not self.console.isHidden():
            total = max(self.root.height() - self.root.handleWidth(), 2)
            height = min(max(120, self.console_height), max(1, total // 3))
            self.root.setSizes([total - height, height])

    def screen(self, *_):
        if self.window.isFullScreen():
            self.window.showMaximized()
        else:
            self.window.showFullScreen()
        self.sync()

    def show_tree(self, checked):
        self.remember_sizes()
        self.saved = None
        self.tree.setVisible(checked)
        self.size_panels()
        self.sync()

    def show_console(self, checked):
        self.remember_sizes()
        self.saved = None
        self.console.setVisible(checked)
        self.size_panels()
        self.sync()

    def focus(self, *_):
        if self.saved is None:
            self.remember_sizes()
            self.saved = (not self.tree.isHidden(), not self.console.isHidden())
            self.tree.hide()
            self.console.hide()
        else:
            tree, console = self.saved
            self.saved = None
            self.tree.setVisible(tree)
            self.console.setVisible(console)
            self.size_panels()
        self.sync()

    def reset(self, *_):
        self.saved = None
        self.tree_width, self.console_height = 220, 180
        self.tree.show()
        self.console.hide()
        self.size_panels()
        self.sync()


def install(window):
    if not hasattr(window, '_polia_workspace'):
        window._polia_workspace = WorkspaceLayout(window)
    return window._polia_workspace
