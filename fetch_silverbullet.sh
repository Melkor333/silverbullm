#!/usr/bin/env ysh

const SB_VERSION = "2.10.0"

mkdir -p bin
cd bin
rm -f silverbullet-server-linux-x86_64.zip
wget https://github.com/silverbulletmd/silverbullet/releases/download/${SB_VERSION}/silverbullet-server-linux-x86_64.zip

rm sb
unzip silverbullet-server-linux-x86_64.zip
rm silverbullet-server-linux-x86_64.zip
