import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { get } from './api.js'

// Who's using the app (guest or account), their kitchen and their chefs, shared by every page.
const HouseholdContext = createContext(null)

export function HouseholdProvider({ children }) {
  const [household, setHousehold] = useState(null)
  const [skills, setSkills] = useState([])
  const [error, setError] = useState(null)
  const reload = useCallback(async () => {
    try {
      const [me, skillList] = await Promise.all([get('me'), get('skills')])
      setHousehold(me)
      setSkills(skillList)
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => { reload() }, [reload])
  return (
    <HouseholdContext.Provider value={{ household, skills, reload, error }}>
      {children}
    </HouseholdContext.Provider>
  )
}

export function useHousehold() {
  return useContext(HouseholdContext)
}
