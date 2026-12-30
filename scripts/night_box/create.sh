#!/bin/bash
# Creates the night box. Run once in Cloud Shell: create.sh DRIVE_FOLDER_ID [REF]. Safe to repeat.
set -u
FOLDER=$1; REF=${2:-main}; P=attention-gdelt; ZONE=us-central1-a; NAME=night-box
SA=$NAME@$P.iam.gserviceaccount.com
g() { gcloud --project="$P" --quiet "$@"; }
g services enable compute.googleapis.com drive.googleapis.com iap.googleapis.com
g iam service-accounts describe "$SA" >/dev/null 2>&1 || g iam service-accounts create $NAME --display-name="Night box"
# A network of its own: nothing may connect except Google's own sign-in window (identity-aware proxy).
g compute networks describe night-net >/dev/null 2>&1 || g compute networks create night-net --subnet-mode=auto
g compute firewall-rules describe night-net-iap-ssh >/dev/null 2>&1 ||
  g compute firewall-rules create night-net-iap-ssh --network=night-net --direction=INGRESS --allow=tcp:22 --source-ranges=35.235.240.0/20
curl -fsSL "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/$REF/scripts/night_box/setup.sh" -o /tmp/setup.sh || exit 1
g compute instances describe $NAME --zone=$ZONE >/dev/null 2>&1 ||
  g compute instances create $NAME --zone=$ZONE --machine-type=e2-standard-2 --network=night-net \
    --image-family=debian-12 --image-project=debian-cloud --boot-disk-size=30GB --boot-disk-type=pd-balanced \
    --shielded-secure-boot --service-account="$SA" --scopes=https://www.googleapis.com/auth/drive \
    --metadata=nightbox-folder="$FOLDER",nightbox-ref="$REF" --metadata-from-file=startup-script=/tmp/setup.sh
g compute instances list; echo "IDENTITY $SA"; echo CREATE-FINISHED
