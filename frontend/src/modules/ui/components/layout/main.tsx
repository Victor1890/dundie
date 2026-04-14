interface Props {
  children: React.ReactNode;
}

export function MainLayout({ children }: Readonly<Props>) {
  return (
    <main className="layout-container min-h-screen bg-background">
      {children}
    </main>
  );
}
