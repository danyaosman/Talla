export function Skeleton({className=""}:{className?:string}){
  return <span aria-hidden="true" className={`skeleton ${className}`}/>;
}

export function NavigationSkeleton({profile}:{profile:boolean}){
  return <nav aria-hidden="true" className="flex flex-wrap items-center gap-4">
    <Skeleton className="w-10"/><Skeleton className="w-28"/>
    {!profile && <Skeleton className="skeleton-action w-16"/>}
    <Skeleton className="skeleton-action w-20"/>
  </nav>;
}

export function StudioSkeleton(){
  return <main className="studio" aria-busy="true">
    <h1 className="sr-only">Personal Styling Studio</h1>
    <span role="status" className="sr-only">Loading Studio</span>
    <div className="studio-pair grid gap-4" aria-hidden="true">
      <section className="call-panel">
        <div className="video relative grid aspect-video place-items-center overflow-hidden rounded-2xl">
          <h2>Your private fitting room</h2>
          <span className="call-status"><Skeleton className="w-16"/></span>
          <div className="controls">{[0,1,2].map(i=><Skeleton key={i} className="control"/>)}</div>
        </div>
        <div className="call-info"><Skeleton className="mx-auto my-1 w-4/5"/></div>
      </section>
      <section className="transcript">
        <h2>Conversation</h2>
        <div className="conversation-log"><Skeleton className="my-2 w-2/5"/></div>
      </section>
      <section className="outfit-panel">
        <div className="flex"><h2>Your selection</h2></div>
        <div className="empty-look">
          <div className="flex w-full max-w-xs items-center gap-4">
            <Skeleton className="skeleton-piece"/>
            <div className="grid flex-1 gap-3">
              <Skeleton className="w-1/2"/><Skeleton/><Skeleton className="w-2/3"/>
            </div>
          </div>
        </div>
      </section>
      <section className="preview-panel">
        <h2>Virtual try-on</h2>
        <div className="preview-rest gap-3">
          <Skeleton className="skeleton-action w-10"/><Skeleton className="w-32"/><Skeleton className="w-2/3"/>
        </div>
      </section>
    </div>
    <div className="manual-look py-3"><Skeleton className="w-48"/></div>
  </main>;
}

export function ProfileFieldsSkeleton(){
  return <div aria-busy="true">
    <span className="sr-only" role="status">Loading preferences</span>
    <Skeleton className="my-4 w-2/3"/>
    <Skeleton className="my-5 w-32"/>
    <div className="aesthetics" aria-hidden="true">
      {[0,1,2].map(i=><div key={i} className="aesthetic"><Skeleton className="style-art"/></div>)}
    </div>
    <Skeleton className="my-5 w-1/3"/>
  </div>;
}

export function ProfileSkeleton(){
  return <main className="profile-shell" aria-busy="true">
    <aside className="profile-side" aria-hidden="true">
      <div className="profile-mark"/>
      <h1>My profile</h1><p>Your personal style space</p>
      <nav>{Array.from({length:6},(_,i)=><Skeleton key={i} className="skeleton-action min-w-24"/>)}</nav>
    </aside>
    <div className="profile-form">
      <div className="profile-pane">
        <h2>Your style, your way.</h2>
        <ProfileFieldsSkeleton/>
      </div>
      <footer><Skeleton className="skeleton-action ml-auto w-28"/></footer>
    </div>
  </main>;
}
