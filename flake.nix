{
  description = "Linux Computer Use provider for DeepSeek Harness";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      eachSystem = f: nixpkgs.lib.genAttrs systems (system: f (import nixpkgs { inherit system; }));
      giPath =
        pkgs:
        nixpkgs.lib.makeSearchPath "lib/girepository-1.0" [
          pkgs.glib.out
          pkgs.gtk3.out
          pkgs.at-spi2-core.out
          pkgs.gdk-pixbuf.out
          pkgs.pango.out
          pkgs.graphene.out
          pkgs.harfbuzz.out
          pkgs.gobject-introspection.out
        ];
      libraryPath =
        pkgs:
        nixpkgs.lib.makeLibraryPath [
          pkgs.glib
          pkgs.gtk3
          pkgs.at-spi2-core
          pkgs.gdk-pixbuf
          pkgs.pango
          pkgs.graphene
          pkgs.harfbuzz
          pkgs.cairo
        ];
      python = pkgs: pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
    in
    {
      devShells = eachSystem (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (python pkgs)
            pkgs.nodejs_26
            pkgs.just
            pkgs.ruff
            pkgs.prettier
            pkgs.nixfmt
            pkgs.actionlint
            pkgs.git
          ];
          shellHook = ''
            export GSETTINGS_BACKEND=memory
            export GI_TYPELIB_PATH=${giPath pkgs}
            export LD_LIBRARY_PATH=${libraryPath pkgs}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
          '';
        };
      });

      formatter = eachSystem (pkgs: pkgs.nixfmt);
    };
}
