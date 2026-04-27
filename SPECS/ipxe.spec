%global qemuroms 10222000:pcnet 10ec8029:ne2k_pci 10ec8139:rtl8139 15ad07b0:vmxnet3 80861209:eepro100 8086100e:e1000 1af41000:virtio 808610d3:e1000e

%global date 20260101
%global hash 7c39c04

# debuginfo тут обычно бесполезен и иногда конфликтует
%global debug_package %{nil}

# legacy ROMs (allroms) по умолчанию ВЫКЛЮЧЕНО (иначе ловим zbin overflow)
%bcond_with legacy_roms

Name:           ipxe
Epoch:          1
Version:        %{date}
Release:        1%{?dist}
Summary:        PXE boot firmware (iPXE) for Proxmox/QEMU / PXE-прошивка сетевой загрузки iPXE для Proxmox/QEMU

License:        GPL-2.0-only AND (GPL-2.0-only OR MPL-1.1) AND ISC AND MIT AND BSD-2-Clause AND BSD-3-Clause
URL:            https://ipxe.org/
Source0:        %{name}-%{version}-git%{hash}.tar.gz
Patch1:         0001-build-customize-configuration.patch

Packager:       ООО "НАЙС СОФТ ГРУПП" 5024245440 <niceos@ncsgp.ru>
Vendor:         NiceSOFT
Distribution:   NiceOS.Core
BugURL:         https://niceos.ru/package/%{name}

ExclusiveArch:  x86_64

Provides:       gpxe = %{epoch}:%{version}-%{release}
Obsoletes:      gpxe < %{epoch}:%{version}-%{release}

Requires:       %{name}-bootimgs = %{epoch}:%{version}-%{release}
Requires:       %{name}-roms-qemu = %{epoch}:%{version}-%{release}

%description
iPXE is an open source network boot firmware. This build is tailored for Proxmox/QEMU and uses the following layout:
ROMs are installed into /usr/share/ipxe and /usr/share/ipxe.efi with pxe-*/efi-* symlinks.

%description -l ru
iPXE — прошивка с открытым исходным кодом для сетевой загрузки. Эта сборка ориентирована на Proxmox/QEMU и использует следующий макет:
ROM’ы устанавливаются в /usr/share/ipxe и /usr/share/ipxe.efi, дополнительно создаются символические ссылки pxe-*/efi-*.

%package bootimgs
Summary:        Network boot loader images (USB, CD, floppy, UNDI, EFI) / Образы загрузчика (USB, CD, дискета, UNDI, EFI)
BuildArch:      noarch

%description bootimgs
This subpackage contains iPXE boot images in USB, CD, floppy and PXE UNDI formats, plus EFI binaries for x86/x86_64.

%description -l ru bootimgs
Этот подпакет содержит образы iPXE для загрузки с USB, CD, дискеты и PXE UNDI, а также EFI-бинарники для x86/x86_64.

%package roms
Summary:        Option ROM images in .rom format (legacy set; optional) / Образы Option ROM в формате .rom (наследный набор; опционально)
BuildArch:      noarch
Requires:       %{name}-roms-qemu = %{epoch}:%{version}-%{release}

%description roms
This subpackage contains iPXE Option ROM images in .rom format for non-QEMU (legacy) use.
By default legacy ROMs are not built to avoid zbin overflow, but the package is kept for compatibility.

Enable legacy build with:
  rpmbuild ... --with legacy_roms

%description -l ru roms
Этот подпакет содержит образы iPXE Option ROM в формате .rom для не-QEMU (наследного) использования.
По умолчанию legacy ROM’ы не собираются, чтобы избежать проблем zbin overflow, но подпакет сохранён для совместимости.

Включить сборку legacy ROM’ов можно так:
  rpmbuild ... --with legacy_roms

%package roms-qemu
Summary:        Option ROMs supported by QEMU (pxe-*.rom and efi-*.rom) / Option ROM’ы для QEMU (pxe-*.rom и efi-*.rom)
BuildArch:      noarch
Provides:       ipxe-roms-qemu = %{epoch}:%{version}-%{release}
Obsoletes:      gpxe-roms-qemu < %{epoch}:%{version}-%{release}

%description roms-qemu
This subpackage contains iPXE ROMs for devices emulated by QEMU.
Files and symlinks match QEMU expectations under /usr/share/ipxe and /usr/share/ipxe.efi.

%description -l ru roms-qemu
Этот подпакет содержит ROM’ы iPXE для устройств, эмулируемых QEMU.
Файлы и символические ссылки соответствуют ожиданиям QEMU в /usr/share/ipxe и /usr/share/ipxe.efi.

BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  perl
BuildRequires:  binutils
BuildRequires:  liblzma-devel
BuildRequires:  xz
BuildRequires:  xorriso
BuildRequires:  mtools
BuildRequires:  syslinux
BuildRequires:  /usr/bin/EfiRom

%prep
%autosetup -n %{name}-master -p1

# ath9k слишком большой для option ROM и не нужен
rm -rf src/drivers/net/ath/ath9k ||:

%build
# iPXE/ld ломается, если SOURCE_DATE_EPOCH пустой или не число (получается --defsym ...= )
if [ -n "${SOURCE_DATE_EPOCH-}" ] && ! printf '%s' "$SOURCE_DATE_EPOCH" | grep -Eq '^[0-9]+$'; then
  unset SOURCE_DATE_EPOCH
fi
: "${SOURCE_DATE_EPOCH:=$(date +%s)}"
export SOURCE_DATE_EPOCH

make_ipxe() {
  %make_build -C src \
    NO_WERROR=1 V=1 \
    GITVERSION=%{hash} \
    "$@"
}

# EFI x86/x86_64
make_ipxe bin-i386-efi/ipxe.efi \
          bin-x86_64-efi/ipxe.efi \
          bin-x86_64-efi/snponly.efi

# ISO/USB/Floppy/UNDI
# (НЕ вызываем allroms по умолчанию: он часто падает на zbin overflow)
make_ipxe ISOLINUX_BIN=%{_datadir}/syslinux/isolinux.bin \
          bin/undionly.kpxe \
          bin/ipxe.{dsk,iso,usb,lkrn}

%if %{with legacy_roms}
# Полный набор legacy ROMs (может падать на некоторых окружениях/конфигах)
make_ipxe allroms
%endif

# ===== Только ROM’ы для QEMU =====
mkdir -p src/bin-combined
for romstr in %{qemuroms}; do
  rom="${romstr%%:*}"

  make_ipxe CONFIG=qemu "bin/${rom}.rom"
  make_ipxe CONFIG=qemu "bin-x86_64-efi/${rom}.efidrv"

  vid="0x${rom%%????}"
  did="0x${rom#????}"

  EfiRom -f "$vid" -i "$did" --pci23 \
         -ec "src/bin-x86_64-efi/${rom}.efidrv" \
         -o  "src/bin-combined/${rom}.eficrom"

  src/util/catrom.pl \
      "src/bin/${rom}.rom" \
      "src/bin-combined/${rom}.eficrom" \
      > "src/bin-combined/${rom}.rom"

  EfiRom -d "src/bin-combined/${rom}.rom"

  # Обрезаем/дополняем до минимум 256KiB
  truncate -s \>256K "src/bin-combined/${rom}.rom"
done

%install
# filelists (лежать должны в BUILD dir, не в buildroot)
: > rom.list
: > qemu.rom.list

install -d -m 0755 %{buildroot}%{_datadir}/%{name}
install -d -m 0755 %{buildroot}%{_datadir}/%{name}.efi

# Boot images -> /usr/share/ipxe
install -m 0644 src/bin/undionly.kpxe %{buildroot}%{_datadir}/%{name}/
install -m 0644 src/bin/ipxe.{iso,usb,dsk,lkrn} %{buildroot}%{_datadir}/%{name}/

# EFI binaries -> /usr/share/ipxe
install -m 0644 src/bin-i386-efi/ipxe.efi      %{buildroot}%{_datadir}/%{name}/ipxe-i386.efi
install -m 0644 src/bin-x86_64-efi/ipxe.efi    %{buildroot}%{_datadir}/%{name}/ipxe-x86_64.efi
install -m 0644 src/bin-x86_64-efi/snponly.efi %{buildroot}%{_datadir}/%{name}/snponly-x86_64.efi

# ---- legacy roms пакет никогда не должен быть пустым ----
# Кладём “заглушку”, чтобы ipxe-roms всегда собирался без "Empty %files"
install -d -m 0755 %{buildroot}%{_datadir}/%{name}/roms
cat > %{buildroot}%{_datadir}/%{name}/roms/README.legacy-roms <<'EOF'
This directory is reserved for non-QEMU (legacy) iPXE ROMs.
NiceOS build defaults to QEMU-only ROMs to avoid zbin overflow issues.
Enable full legacy ROM build with: rpmbuild ... --with legacy_roms
EOF
echo "%{_datadir}/%{name}/roms/README.legacy-roms" >> rom.list

%if %{with legacy_roms}
# Установим legacy ROM’ы, которые реально появились (кроме QEMU PCIID, чтобы не дублировать)
qemu_pciids=""
for romstr in %{qemuroms}; do
  qemu_pciids="${qemu_pciids} ${romstr%%:*}"
done

if ls src/bin/*.rom >/dev/null 2>&1; then
  for img in src/bin/*.rom; do
    b="$(basename -- "$img")"
    pci="${b%.rom}"
    skip=0
    for q in $qemu_pciids; do
      [ "$pci" = "$q" ] && skip=1 && break
    done
    [ $skip -eq 1 ] && continue

    install -m 0644 "$img" "%{buildroot}%{_datadir}/%{name}/roms/$b"
    echo "%{_datadir}/%{name}/roms/$b" >> rom.list
  done
fi
%endif

# ---- Набор для QEMU: BIOS ROM + комбинированный (EFI) ROM + символические ссылки ----
for romstr in %{qemuroms}; do
  rom="${romstr%%:*}"
  qemuname="${romstr#*:}"

  # BIOS option ROM (pxe-*.rom)
  install -m 0644 "src/bin/${rom}.rom" "%{buildroot}%{_datadir}/%{name}/${rom}.rom"
  echo "%{_datadir}/%{name}/${rom}.rom" >> qemu.rom.list

  # Комбинированный ROM с EFI-драйвером (efi-*.rom)
  install -m 0644 "src/bin-combined/${rom}.rom" "%{buildroot}%{_datadir}/%{name}.efi/${rom}.rom"
  echo "%{_datadir}/%{name}.efi/${rom}.rom" >> qemu.rom.list

  # Символические ссылки в стиле QEMU
  ln -s "${rom}.rom" "%{buildroot}%{_datadir}/%{name}/pxe-${qemuname}.rom"
  ln -s "${rom}.rom" "%{buildroot}%{_datadir}/%{name}.efi/efi-${qemuname}.rom"
done

# Чистка мусора (унифицированное правило для пакетов)
find %{buildroot} -type f -name .packlist -delete
find %{buildroot} -type f -name '*.bs' -size 0 -delete
%{_fixperms} %{buildroot}

%files
%license COPYING COPYING.GPLv2 COPYING.UBDL

%files bootimgs
%license COPYING COPYING.GPLv2 COPYING.UBDL
%dir %{_datadir}/%{name}
%{_datadir}/%{name}/ipxe.iso
%{_datadir}/%{name}/ipxe.usb
%{_datadir}/%{name}/ipxe.dsk
%{_datadir}/%{name}/ipxe.lkrn
%{_datadir}/%{name}/ipxe-i386.efi
%{_datadir}/%{name}/ipxe-x86_64.efi
%{_datadir}/%{name}/snponly-x86_64.efi
%{_datadir}/%{name}/undionly.kpxe

%files roms -f rom.list
%license COPYING COPYING.GPLv2 COPYING.UBDL
%dir %{_datadir}/%{name}/roms

%files roms-qemu -f qemu.rom.list
%license COPYING COPYING.GPLv2 COPYING.UBDL
%dir %{_datadir}/%{name}
%{_datadir}/%{name}/pxe-*.rom
%dir %{_datadir}/%{name}.efi
%{_datadir}/%{name}.efi/efi-*.rom

%changelog
* Thu Jan 01 2026 NiceOS Team <niceos@ncsgp.ru> - %{epoch}:%{version}-1
- Первая сборка для НАЙС.ОС
